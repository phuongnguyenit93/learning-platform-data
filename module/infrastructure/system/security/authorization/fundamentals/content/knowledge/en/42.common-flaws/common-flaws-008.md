# Overbroad Roles: Roles Granted Excessive Privileges

## Learning Objectives

After this lesson, you will be able to:

- Identify **overbroad roles** in an RBAC model: a role holding too many permissions, too many resources, or an operational scope exceeding job duties.
- Distinguish overbroad roles from missing authorization checks, role creep, role explosion, and cross-tenant access flaws.
- Analyze permissions using the four-tuple **subject, action, resource, and context**.
- Redesign roles around **least privilege**, combining RBAC with ABAC, ownership, object-level grants, and tenant boundaries.
- Test role assignments, permission inheritance, and unintended privilege paths; plan privilege reductions without breaking legitimate workflows.

## 1. What is an overbroad role?

In **Role-Based Access Control (RBAC)**, permissions are typically assigned to **roles**, and users or service accounts are assigned one or more roles. A role becomes **overbroad** when its permission set or scope exceeds what is required to perform assigned duties.

For example, a `content-editor` role ought only to edit articles within its tenant, yet also holds:

~~~text
content-editor
  article:read
  article:update
  article:publish
  user:delete                 <-- unrelated to editorial duties
  member:assign_role         <-- can create a self-escalation path
  customer-data:export_all   <-- sensitive data, overly broad scope
~~~

This remains an authorization flaw **even if** the backend invokes `authorize()` on every endpoint and that function operates strictly according to the current permission table. The root cause is that **the permission table grants too much**: a dangerous request receives a technically valid `ALLOW` that violates business need and risk tolerance.

**Key distinction:** a missing authorization check is a user-deletion endpoint omitting the `user:delete` check. An overbroad role is an endpoint that **checks** `user:delete`, yet the `content-editor` role was inadvertently **granted** that permission. Both can cause privilege escalation, but their fixes differ.

### A role is one input to a decision, not the whole decision

An authorization decision can be written as:

~~~text
authorize(subject, action, resource, context) -> ALLOW | DENY
~~~

- **Subject:** identity, roles, groups, account status, and current tenant membership.
- **Action:** specific operation, such as `invoice:read`, `invoice:refund`, `role:assign`.
- **Resource:** which invoice/document/account, which tenant, which owner, in what state.
- **Context:** authentication level, time, thresholds, relationship between requester and target, approval rules.

A `manager` role does not automatically mean "allowed to act on every resource". Roles provide **one permission input**; the server must still evaluate resource and context constraints under current policy.

## 2. Scenario: an "editor" role that can export all data

Suppose a SaaS application manages contracts. Initially, the team creates an `editor` role so users can edit contracts. When adding a data export feature, they reuse the existing role wanting "editors to do everything contract-related".

| Stage | Change | Consequence |
| --- | --- | --- |
| Stage 1 | `editor` gets `contract:read` and `contract:update` in tenant | Fits editorial duties |
| Stage 2 | `contract:export_all` added to `editor` | Every editor can pull all data, even contracts they cannot edit |
| Stage 3 | Export API checks `hasPermission("contract:export_all")` | Backend checks correctly, yet grant policy is too broad |
| Stage 4 | An editor downloads sensitive data | Information exposure because the role holds unneeded privileges |

Guarding endpoints with role checks **does not fix** a flaw when the role itself has the wrong scope. You must revisit the **permission model**, accounting for action sensitivity and the resource scope a role may touch.

Another variant: a `tenant-admin` can manage members in `org-a`, yet code treats `tenant-admin` as global admin. An admin of `org-a` then alters roles in `org-b`. This combines **overbroad role** with **missing tenant boundaries**.

## 3. Common manifestations

| Symptom | Example | Why It Is Dangerous |
| --- | --- | --- |
| **Role bundles unrelated functions** | `support-agent` also gets `billing:refund` and `user:delete` | One compromised account unlocks many high-impact actions |
| **Role uses wildcard permissions** | `resource:*` or `*:*` assigned to regular users | Future features silently fall under legacy grants |
| **Role lacks tenant boundaries** | `admin` applies across all orgs despite managing one tenant | Leads directly to cross-tenant access |
| **Role covers all objects of a type** | `editor` edits every tenant document, despite being assigned only a few | Bypasses ownership or object ACLs |
| **Overbroad role inheritance** | `auditor` inherits `operator`, pulling in `secret:rotate` | Sensitive rights leak into a supposedly read-only role |
| **Role includes privilege-granting rights** | `project-owner` has `role:assign_any` | Can escalate self or grant higher privileges than held |
| **Same role shared by humans and services** | `worker` and staff both use `system-admin` | Expands blast radius if a token or service account leaks |
| **Ignores business conditions** | `approver` can approve requests they created themselves | Breaks separation of duties (SoD) |
| **Sensitive actions bundled with routine reads** | `report:read` implicitly grants `report:export_all` | Routine viewing turns into bulk data exfiltration |

### Wildcards and inherited permissions

`contract:*` seems convenient when only `contract:read` and `contract:update` exist. Yet once the team introduces `contract:delete` or `contract:export_all`, the old role suddenly gains the new actions **if the engine resolves wildcards dynamically**.

Therefore, where actions differ in impact, use **explicit permissions** and review new grants. If an engine supports wildcards, verify when expansion occurs and test whenever actions are added. Role inheritance must likewise be analyzed by **effective permissions after expansion**, not just parent/child role names.

## 4. Distinguishing overbroad roles from related issues

| Concept | Nature | Primary Remediation |
| --- | --- | --- |
| **Overbroad role** | Role defines more permissions or wider scope than needed | Split and trim permissions; add resource/tenant/context bounds |
| **Role creep / privilege creep** | Users accumulate roles/permissions over time without revocation | Audit assignments, auto-expire grants, revoke unneeded roles |
| **Role explosion** | Too many hyper-specialized roles make administration unmanageable | Standardize permissions; pair stable roles with ABAC/ACL |
| **Missing authorization check** | Execution path skips permission decision | Add server-side enforcement and guard every path |
| **BOLA/IDOR** | API omits permission check on the concrete object | Verify owner/ACL/tenant of the exact object |
| **Privilege escalation** | Behavior or capability achieving rights beyond allowed bounds | Identify and block escalation paths, fix policies, add regression tests |

These issues can coexist. Holding multiple roles does not automatically mean roles are overbroad; inspect **effective permissions** against actual duties. Conversely, a user holding **one** role can hold enormous power if that role contains `*:*`.

## 5. How to determine a role's true permission scope

### 5.1. Inventory actions instead of trusting role names

Names like `manager`, `editor`, `admin`, or `member` create false confidence. Inventory every permission granted directly, through groups, role inheritance, policy overrides, resource attributes, or delegation.

Example inventory table:

| Action | Viewer | Editor | Tenant admin | Risk |
| --- | --- | --- | --- | --- |
| `document:read` | Allowed, per ACL | Allowed, per ACL | Allowed if policy permits | Medium |
| `document:update` | No | Allowed on assigned, unlocked documents | Per duty and ACL | Medium |
| `document:delete` | No | Not by default | Only when explicitly granted | High |
| `tenant:invite_member` | No | No | Allowed within own tenant | High |
| `role:assign` | No | No | Only target roles within allowlist | Very High |
| `customer:export_all` | No | No | Not by default; requires dedicated grant | Very High |
| `policy:update` | No | No | Not by default | Very High |

This table is an **illustrative model**, not a universal permission list. Every application must define its own functions and sensitivity levels. Specifically, `admin` should not be equated with every security privilege; configuration management, user administration, billing administration, and sensitive data reads often require separation.

### 5.2. Compute effective permissions, including inheritance and scope

~~~mermaid
flowchart TD
    U["Subject: user/service account"] --> A["Tenant-scoped role assignments"]
    A --> B["Expand inherited roles and group memberships"]
    B --> C["Effective permission set"]
    C --> D["Requested action"]
    D --> E["Check resource, tenant, ACL, and ABAC"]
    E --> F{"All mandatory constraints met?"}
    F -->|Yes and granted| G["Server-side ALLOW"]
    F -->|No or missing data| H["DENY / fail safely"]
~~~

When inventorying, never write just `editor → document:update`. Specify:

- **Where?** Assigned at tenant, project, or system-wide level?
- **On which objects?** All documents, owned documents, shared documents, or assigned-group documents?
- **In which state?** Draft, approved, archived, or locked?
- **When?** Only during shift hours, within delegation window, after recent MFA?
- **How does it combine with other roles?** Complementary roles, inherited roles, or mandatory deny rules?

A user who is `editor` in `org-a` and `viewer` in `org-b` must be evaluated using **the role within the resource's tenant**, not by merging both roles into global privileges across every tenant.

### 5.3. Assess the blast radius of a compromised account

A practical test for overbroad privileges is asking: *If an attacker hijacks one session of a user holding this role, which actions can they perform?*

Capabilities like reading sensitive records, bulk data exports, modifying roles, altering policies, enabling impersonation, deleting accounts, or managing secrets act as **impact amplifiers**. The more such rights a single role bundles, the wider the blast radius of an incident.

## 6. Redesigning around least privilege

### Step 1 — Start from business tasks and minimal permissions

Begin with **use cases to fulfill** rather than role names. For example, a support agent only needs to view assigned tickets and send replies:

~~~text
support-agent
  ticket:read_assigned
  ticket:reply_assigned

Do NOT automatically bundle:
  customer:export_all
  billing:refund
  role:assign
  user:delete
~~~

Stable roles should represent coherent business responsibilities. Sensitive actions can be granted via separate conditional roles or permissions, paired with approval or MFA requirements.

### Step 2 — Separate permissions with differing risk profiles

A `billing-staff` role reading invoices rarely needs to issue refunds. Instead of a single `billing-admin` combining `invoice:read`, `invoice:update`, `refund:approve`, and `role:assign`, consider smaller groupings:

~~~text
billing-reader         → invoice:read
billing-operator       → invoice:read, invoice:update_draft
refund-requester       → refund:create
refund-approver        → refund:approve (cannot approve own requests)
tenant-member-manager  → member:invite, role:assign_limited
~~~

Splitting roles helps enforce **separation of duties**, though you must also check **role combinations**. If one user holds both `refund-requester` and `refund-approver`, the application must still block self-approval via transaction-level ABAC/SoD constraints.

Avoid creating a brand-new role for every document or user; that causes **role explosion**. Use roles for relatively stable capabilities and ACLs/ABAC for frequently changing object boundaries.

### Step 3 — Narrow scope by tenant and resource

Permissions should carry explicit bounds:

~~~text
Grant = (subject, role, tenantScope, resourceScope, validUntil?)

Example:
  (alice, editor, org-a, project-42, 2026-12-31)
~~~

These bounds work only when the server uses **verified tenant and resource** at evaluation time. Client-supplied `tenantId=org-a` or `role=editor` never makes those values trustworthy.

For legitimate cross-tenant data reads, model an **explicit exception grant path**; never simply strip tenant checks whenever a shared document appears.

### Step 4 — Apply ABAC and mandatory constraints

Suppose the subject holds `refund:approve`. Authorization remains subject to conditions:

~~~text
canApproveRefund =
  hasPermission(subject, "refund:approve", refund.tenantId)
  AND subject.active
  AND subject.tenantMembershipActive
  AND refund.status == "pending"
  AND refund.requestedBy != subject.id
  AND refund.amount <= subject.approvalLimit
  AND recentMfa(subject.session)
~~~

Thresholds and rules here are illustrative. The point is to prevent a `refund-approver` role from authorizing arbitrary refunds under any circumstance.

**Never let a broad `PERMIT` rule override mandatory `DENY` guardrails.** Test combining algorithms and layered policy evaluation to ensure tenant boundaries, suspended accounts, SoD, and MFA remain enforced.

### Step 5 — Control role assignment

`role:assign` is often more sensitive than routine operational rights. When an admin assigns a role to another user, the server must verify:

1. The actor holds permission to **assign roles**, in the target tenant.
2. The **target role** falls within the subset the actor is authorized to grant; avoid `role:assign_any` when managing ordinary roles.
3. The recipient belongs to the manageable scope; forbid granting global roles through tenant endpoints.
4. The operation satisfies approval or separation-of-duties rules (if applicable).
5. The assignment is audited and affected sessions/tokens/caches are updated or invalidated appropriately.

Prevent designs where a user can grant themselves the highest role simply because they hold `member:update`.

## 7. Code example: overbroad role check vs. improved implementation

### 7.1. Flawed design

A refund approval API checks a generic `manager` role:

~~~ts
// FLAW: role may belong to another tenant or represent team management only.
app.post("/tenants/:tenantId/refunds/:refundId/approve", requireLogin,
  async (req, res) => {
    if (!req.user.roles.includes("manager")) {
      return res.sendStatus(403);
    }

    await refundRepository.approve(req.params.refundId);
    return res.sendStatus(204);
  }
);
~~~

Issues include:

- `manager` may bundle permissions unrelated to refund approval.
- The role is not bound to **the refund's tenant**; `tenantId` in URL is unverified.
- Ignores refund status, monetary limits, creator, or MFA requirements.
- The update does not keep permission decisions and data state consistent together.

### 7.2. Specific permission check with trusted data

The TypeScript below is **architectural pseudocode**; `identity`, `policy`, and `refunds` are hypothetical project interfaces. Business rules and locking must be implemented appropriately for your datastore.

~~~ts
type Decision = "ALLOW" | "DENY";

app.post("/tenants/:tenantId/refunds/:refundId/approve", requireLogin,
  async (req, res, next) => {
    try {
      const actor = req.authenticatedPrincipal; // Server-derived

      await database.transaction(async (tx) => {
        const refund = await tx.refunds.findForUpdate(req.params.refundId);
        if (!refund || refund.tenantId !== req.params.tenantId) {
          throw new NotFoundError();
        }

        const authzFacts = await tx.authorization.loadCurrent({
          subjectId: actor.id,
          tenantId: refund.tenantId,
          action: "refund:approve",
          resourceId: refund.id,
          sessionId: actor.sessionId
        });

        const decision: Decision = await tx.policy.evaluate({
          subject: actor,
          action: "refund:approve",
          resource: refund,
          context: authzFacts
        });
        if (decision !== "ALLOW") throw new ForbiddenError();

        // Same transaction: execute while data/state are locked
        // and permission consistency invariants remain guaranteed.
        await tx.refunds.markApproved(refund.id, actor.id);
        await tx.audit.recordApproval(refund.id, actor.id);
      });

      return res.sendStatus(204);
    } catch (error) {
      return next(error);
    }
  }
);
~~~

`policy.evaluate` must enforce **tenant-scoped `refund:approve` permission**, current active membership, refund status, creator check, limits, and MFA/SoD where applicable. This snippet illustrates responsibilities; if policy depends on data outside the transaction, add version checks or synchronization to prevent *time-of-check to time-of-use* (TOCTOU). On policy service failure, never default to `ALLOW`.

### 7.3. Separating role assignment from general administration

~~~ts
// Pseudocode: permission to manage members != permission to grant any role.
async function assignRole(actorId: string, targetUserId: string,
                          tenantId: string, requestedRole: string) {
  const actor = await identities.getAuthenticatedActor(actorId);
  const allowed = await policy.evaluateFresh({
    subject: actor,
    action: "role:assign",
    resource: { targetUserId, tenantId, requestedRole },
    context: await memberships.loadCurrent(actor.id, tenantId)
  });
  if (allowed !== "ALLOW") throw new ForbiddenError();

  // Role grant rules live in policy; persist and bump permission
  // version consistently, with auditing and stale-session handling.
  await roleAssignments.assignWithinAuthorizedScope({
    actorId: actor.id, targetUserId, tenantId, requestedRole
  });
}
~~~

In real implementations, both **role-grant authorization** and **persisting the assignment** must use proper transaction/version bounds so the actor cannot lose privileges right before commit. Never take a caller-supplied `actorId` as proof of identity; in real routes, derive it from the server-authenticated session.

## 8. Shrinking privileges in an operating system

Narrowing roles can disrupt existing users. Follow a structured process to identify legitimate needs, trim privileges, and verify outcomes without accidentally re-opening access.

### Phase 1 — Inventory and establish a minimal baseline

Collect authoritative sources:

- Role/permission mappings, role inheritance, policy overrides, resource/tenant scopes.
- Users, groups, and service accounts holding roles; when and why they were granted.
- Observed actions over an appropriate time window, cross-checked with business requirements and process owners.
- High-impact permissions such as bulk export, delete, role assignment, policy edit, impersonation, and secret management.

**Never automatically strip a permission merely because logs show no recent usage**: it may serve rare legitimate tasks (e.g., year-end close or recovery), or logs may be incomplete. Confirm with business owners and maintain a break-glass/emergency grant path if needed.

### Phase 2 — Design replacements and diff decisions

Create narrower roles/permissions. Run a **decision diff** across representative cases:

| Case | Old Role `editor` | New Role `document-editor` | Expectation |
| --- | --- | --- | --- |
| Edit assigned document in tenant | `ALLOW` | `ALLOW` | Preserve valid task |
| Edit unshared document | `ALLOW` (overbroad) | `DENY` | Narrow object scope |
| Read document in another tenant | `ALLOW` (flawed) | `DENY` | Block cross-tenant |
| Export all customer data | `ALLOW` (overbroad) | `DENY` | Separate sensitive privilege |
| Assign admin role | `ALLOW` (overbroad) | `DENY` | Prevent self-escalation |
| View permitted metadata | `ALLOW` | `ALLOW` | Preserve needed read function |

Old-role `ALLOW` cases may stem from flawed mappings or enforcement; **the table illustrates such flaws** to highlight impacts needing verification.

### Phase 3 — Test and roll out under control

1. Test the new policy in staging with simulated multi-tenant, multi-owner, multi-role, and multi-state data.
2. Run **shadow evaluation** if architecture supports it: compare new decisions against live decisions without impacting users.
3. Obtain sign-off from business owners and security for sensitive privileges.
4. Migrate assignments to the new roles within verified scopes; prepare handling for impacted workflows.
5. Revoke legacy mappings, bump permission versions, invalidate decision caches, and refresh sessions/tokens where policy requires.
6. Monitor new `DENY` errors, high-risk actions still receiving `ALLOW`, and audit logs; handle exceptions via an approved workflow.

**Rollbacks** also require security review: reverting to legacy roles re-opens overbroad privileges. When a legitimate task is blocked, prefer **granting the exact scoped permission** or deploying a targeted policy hotfix rather than restoring all dangerous rights.

### Phase 4 — Periodic access reviews

Privileges grow over time if only added and never revoked. Maintain:

- Owners and business descriptions for each role/permission.
- Request, approval, expiration, and revocation workflows for elevated rights.
- Assignment reviews upon team transfers, offboarding, or duty changes.
- Audits of wildcard roles, globally scoped service accounts, and cross-tenant rights.
- An audit trail showing who granted which role to whom, why, and since when.

## 9. Testing to detect overbroad roles

### 9.1. Scenario matrix

| ID | Subject / Context | Action | Expectation |
| --- | --- | --- | --- |
| T01 | `document-editor` in `org-a`, assigned `draft` document | `document:update` | `ALLOW` |
| T02 | Same editor, `locked` document | `document:update` | `DENY` |
| T03 | Same editor, document in `org-b` | `document:read` | `DENY` absent valid cross-tenant share |
| T04 | Any `document-editor` | `customer:export_all` | `DENY` |
| T05 | Any `document-editor` | `role:assign` | `DENY` |
| T06 | `tenant-admin` of `org-a` | Grant `viewer` in `org-a` per policy | `ALLOW` |
| T07 | `tenant-admin` of `org-a` | Grant `platform-admin` or role in `org-b` | `DENY` |
| T08 | User with `refund:approve`, self-approving own refund | `refund:approve` | `DENY` per SoD |
| T09 | Read-only report user | `report:export_all` | `DENY` |
| T10 | Role revoked, old session/token unexpired | Retry previously valid action | `DENY` within committed revocation latency |
| T11 | Service account scoped to export `org-a` | Read `org-b` data | `DENY` |
| T12 | New role inheriting parent role | All effective actions after inheritance expansion | No sensitive privileges outside spec |

Include both permitted and denied cases. A policy that denies everything makes negative tests "green" while breaking business functionality.

### 9.2. TypeScript test example

This is an **illustrative test pattern** using `Vitest` syntax. `createFixture`, `api`, `db`, and `auth` are hypothetical project helpers; this lesson does not require running the snippet as a standalone suite.

~~~ts
import { describe, it, expect } from "vitest";

describe("overbroad role regression", () => {
  it("document editor cannot export all customer data", async () => {
    const f = await createFixture();
    const exportJobsBefore = await f.db.listCustomerExportJobs("org-a");

    const res = await f.api.as("editor-org-a").post(
      "/api/tenants/org-a/customers/export-all",
      {}
    );

    expect([403, 404]).toContain(res.status);
    expect(await f.db.listCustomerExportJobs("org-a"))
      .toEqual(exportJobsBefore);
  });

  it("tenant admin cannot grant a platform admin role", async () => {
    const f = await createFixture();
    const before = await f.db.getPrivilegeSnapshot("alice");

    const res = await f.api.as("tenant-admin-org-a").post(
      "/api/tenants/org-a/members/alice/roles",
      { role: "platform-admin" }
    );

    expect([403, 404]).toContain(res.status);
    expect(await f.db.getPrivilegeSnapshot("alice")).toEqual(before);
  });

  it("editor role cannot cross tenant boundaries", async () => {
    const f = await createFixture();
    const res = await f.api.as("editor-org-a").get(
      "/api/tenants/org-b/documents/doc-b1"
    );

    expect([403, 404]).toContain(res.status);
    expect(res.body).not.toContainSensitiveDocumentData();
  });

  it("scoped editor can still update assigned draft", async () => {
    const f = await createFixture();
    const res = await f.api.as("editor-org-a").patch(
      "/api/tenants/org-a/documents/assigned-draft",
      { title: "Updated" }
    );

    expect(res.status).toBe(200);
    expect((await f.db.getDocument("assigned-draft")).title)
      .toBe("Updated");
  });
});
~~~

`toContainSensitiveDocumentData()` here is an **illustrative custom matcher**; real implementations must assert explicitly which sensitive fields or values must never appear. Likewise, `403` vs `404` must follow the actual API contract rather than accepting arbitrary responses.

When a `DENY` test passes, verify **zero side effects**: role assignments unchanged, no export jobs created, no writes performed, no unauthorized business events emitted. Testing real APIs through middleware and services reveals when an overbroad role combines with a path missing boundaries.

### 9.3. Testing effective permissions and changes over time

Add checks for:

- **Static permission review:** new roles contain no dangerous wildcards, granted permissions stay within allowed lists, inherited roles do not expand privileges beyond spec.
- **Decision diff:** compare `ALLOW`/`DENY` between policy versions before and after tightening roles.
- **Property-based tests:** generate subject × action × tenant × resource × context combinations and verify against approved business rules.
- **Revocation tests:** revoke roles or memberships while sessions/tokens remain live, verifying sensitive APIs no longer honor stale privileges.
- **Cross-path tests:** the same action via REST, GraphQL, bulk APIs, workers, or event consumers obeys identical policies.
- **Policy failure tests:** when roles, tenants, ACLs, or policies cannot be loaded, never default to `ALLOW` from stale role caches.

## 10. Common mistakes when fixing overbroad roles

| Mistake | Why It Fails to Solve It | Better Approach |
| --- | --- | --- |
| Adding `hasRole("editor")` on every API | Role still bundles inappropriate rights and may cross tenants | Check action permissions and actual scope |
| Renaming `admin` to `manager` | Effective permission set stays identical | Inspect permission mappings and enforced policy |
| Splitting roles without object bounds | New editors still edit all tenant documents of that type | Combine ACLs/ownership/ABAC |
| Keeping wildcards "for future convenience" | Future actions automatically become granted | Explicit permissions and per-action review |
| Letting tenant-admins assign any role | Can assign global roles or escalate themselves | Role assignment must validate target role, tenant, recipient |
| Focusing on users while forgetting service accounts | Workers may read or export across all tenants | Scope service accounts and verify delegated rights |
| Reading role names solely from JWTs | Roles may have been revoked since token issuance | Check current permissions/epochs per consistency rules |
| Tightening roles then reverting completely on bug | Re-introduces the overbroad vulnerability | Grant targeted scoped permissions or reviewed hotfix |
| Ignoring role combinations | Two seemingly safe roles together can bypass SoD | Enforce separation of duties on the action |
| Asserting only HTTP `403` | Data or jobs may still have mutated | Assert DB, queues, files, and related audits |

## 11. Scenario exercise

An invoicing platform defines an `operations-manager` role with these permissions:

~~~text
invoice:read
invoice:update
invoice:approve
refund:create
refund:approve
customer:export_all
member:assign_role
tenant:manage
~~~

This role is assigned to customer support team leads in tenant `org-a`. Their daily duties involve viewing invoice details and updating support status, yet the system currently applies permissions across every organizational resource. Users can also supply `tenantId` in requests and the system does not consistently verify membership in that tenant.

**Tasks:**

1. Identify permissions exceeding the described duties and explain the risks if an `operations-manager` account is compromised.
2. Design at least two narrower roles and explain the accompanying resource/tenant/ABAC conditions.
3. Propose how to stop users from creating a refund request and approving it themselves.
4. Build a test matrix covering the same user acting on `org-a` invoices, `org-b` invoices, and unassigned resources.
5. Outline how to migrate users to the new roles, monitor unexpected `DENY`s, and accommodate legitimate business needs without restoring all legacy privileges.
6. How would you verify that role inheritance, service accounts, and unexpired tokens retain no out-of-scope privileges after the change?

**Reference hints:** `customer:export_all`, `member:assign_role`, `tenant:manage`, and refund/approval permissions beyond support duties should be separated or granted only for approved responsibilities. The new model must bind actions to the exact tenant, object, and context; enforce SoD on refunds; test both valid `ALLOW` and API `DENY` cases while verifying side effects. Rollout should use permission versioning, cache invalidation, and evaluation of active sessions/tokens.

## 12. Takeaways

**An overbroad role is a design or configuration flaw granting more permissions or wider scope than needed.** A backend can perform every permission check properly yet still allow dangerous operations if roles are configured too broadly.

To prevent it, grant permissions by **specific action**, constrain **tenant and resource scopes**, apply **ABAC/ACL/SoD** for context-dependent rules, tightly govern role assignment, and regularly audit **effective permissions**. Testing what a role **must not do** is just as vital as testing what it **must do**.
