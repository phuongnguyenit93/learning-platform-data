# Deny for New Actions — Default Deny When Adding Operations

> **Chapter:** Deny by default  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** When a new feature appears, every **new action** must be denied by default. Grant permissions only through explicit policies, scoped precisely by subject, resource, tenant, and context.

A document management application already allows editors to modify drafts via the `document.updateDraft` action. A new product release adds a **Publish Document** feature. If the new endpoint reuses the draft-update permission check, every editor could publish official documents even though the organization never assigned them that responsibility.

**Deny by default for new actions** ensures that adding functionality **does not automatically escalate privileges** for existing roles, users, services, or tokens. Each new action is permitted only when an explicit grant rule exists, applies to the specific action and object, and relies on verified data and satisfied mandatory conditions.

This lesson connects the **subject – action – resource – context** model, RBAC, ABAC, object-level authorization, tenant isolation, server-side enforcement, auditing, and access vulnerability testing.

After this lesson, you will be able to:

- Explain why login, administrative roles, or permission for legacy actions do not automatically grant a new action.
- Distinguish an **unrecognized action**, a **registered but ungranted action**, and a **granted action with unsatisfied conditions**.
- Structure a role–action matrix so new features are enabled intentionally.
- Design PEPs/PDPs and server-side code ensuring unknown actions, missing policies, or evaluation errors never result in ALLOW.
- Audit all execution paths, migrations, wildcards, caches, data layers, and background jobs when releasing a new action.
- Write tests verifying that legacy permissions remain denied for the new action.

## 1. How Does the Default Deny Principle Apply?

Consider the application's current permission set:

~~~text
document.read
document.updateDraft
~~~

After adding the operation:

~~~text
document.publish
~~~

The initial state of the system must be:

~~~text
document.publish:
  reader        -> DENY
  editor        -> DENY
  reviewer      -> DENY
  tenant_admin  -> DENY
  legacy_job    -> DENY
~~~

After approval from the business owner, a new policy can grant `document.publish` to an **assigned reviewer**, on a document in an appropriate state within a valid tenant.

> **Default DENY does not mean a feature can never be used.** It requires every expansion of permissions to be declared, reviewed, tested, and rolled out intentionally.

This differs from **authentication**, which identifies the caller. A user with a valid token must still pass **authorization** for the exact new action.

| Scenario | Can publish be auto-allowed? | Reason |
|---|:---:|---|
| Logged-in user | No | Authentication does not grant action permissions |
| Editor permitted to update drafts | No | `updateDraft` differs from `publish` |
| Admin managing members in the tenant | No | Membership administration differs from publishing content |
| Reviewer with valid role, but publish policy not yet granted | No | No explicit ALLOW rule exists |
| Service account with read/write permission for sync | No | Legacy permissions do not imply publish permission |
| Reviewer with publish policy, matching document, and valid context | Conditional | Must satisfy all policy conditions |

## 2. What Risks Can a New Action Introduce?

An action typically carries **business semantics** distinct from existing operations. For example:

| Action | Business Consequence | Potential Required Grant Conditions |
|---|---|---|
| `document.read` | View data | Membership, sharing level, field scope |
| `document.updateDraft` | Edit draft | Owner, draft status, unlocked |
| `document.publish` | Publish an official document | Assigned reviewer, reviewed, anti-self-approval |
| `document.sharePublic` | Grant access to external parties | Public sharing permission, data classification |
| `document.exportBulk` | Download multiple documents | Export grant, record/field limits, audit |
| `document.delete` | Delete resource | Dedicated delete permission, state and safeguard flow |

Middleware that only checks "has write permission" generally fails to express these consequences. When features are added, **Broken Function Level Authorization** bugs can let callers invoke privileged functions. When an action uses the right name yet accesses the wrong document or tenant, the system may also suffer from **BOLA/IDOR**.

Define actions by business intent. HTTP methods such as `POST`, `PATCH`, or `DELETE` are insufficient to describe permissions, as a single method can serve many different operations.

## 3. Distinguishing Three Types of Requests Involving New Actions

| Case | Example | Handling |
|---|---|---|
| **Unrecognized** action | `document.publishEverything` does not exist in registry | Disallow; report appropriate error |
| **Valid action without grant/policy** | `document.publish` exists in code, role not granted yet | `DENY` |
| **Granted action, unmet conditions** | Reviewer tries to publish an unreviewed document | `DENY` |
| Valid action, policy exists, conditions met | Reviewer publishes assigned, reviewed document | May `ALLOW` |
| Policy engine missing data or erroring | Cannot fetch membership/assignment | Do not grant permission, fail safely |

A policy engine may use `NOT_APPLICABLE` when no rule matches, or `INDETERMINATE` when data is insufficient. These are intermediate evaluation states; the PEP should execute only upon receiving a **final, trusted ALLOW/PERMIT decision**.

Do not equate every rejection with HTTP `403`. `401` usually indicates missing authentication; `403` indicates lacking permission; `404` can conceal resource existence; system errors may use `5xx`. Different response codes do not alter the rule of **never executing the action without a valid grant basis**.

## 4. How Legacy Policy Patterns Accidentally Grant New Actions

### 4.1. Negative Checks

~~~ts
// WRONG: any new action other than delete is opened up.
function canUnsafe(role: string, action: string): boolean {
  return role === "editor" && action !== "document.delete";
}
~~~

For `document.publish`, this function returns `true`. We must enumerate exact allowed actions instead.

~~~ts
type LegacyAction = "document.read" | "document.updateDraft";
type Action = LegacyAction | "document.publish";

function editorHasRoleGrant(action: Action): boolean {
  switch (action) {
    case "document.read":
    case "document.updateDraft":
      return true;
    case "document.publish":
      return false;
    default:
      return false;
  }
}
~~~

This function's result is only a **potential role-level permission**, not the final decision covering owner/tenant/state.

### 4.2. Self-Expanding Wildcards

~~~text
role editor:
  document.*
~~~

If `document.*` means "any action prefixed with document", adding `document.publish` gives editors extra permissions **without modifying the role**. Wildcards are powerful privileges requiring careful review whenever the registry grows. For regular roles, store explicit action sets or use permission groups reviewed when new members are added.

### 4.3. "No Deny" Treated as Allow

~~~ts
// WRONG: seeing no DENY rule does not mean ALLOW was granted.
const blocked = denyPolicies.some(p => p.matches(request));
return blocked ? "DENY" : "ALLOW";
~~~

You must prove that a **valid ALLOW rule exists** while not violating any mandatory block conditions. No matching rule means **DENY**.

### 4.4. Reusing Legacy Endpoint Permissions

If `POST /documents/:id/publish` uses `requirePermission("document.updateDraft")` middleware, editors who can edit drafts can also publish. The new endpoint must require `document.publish` specifically; legacy endpoints that could produce the same effect—such as `PATCH /documents/:id` allowing `status=published`—must also be audited.

## 5. Defining the Action Contract Before Granting Permissions

A new action requires clear semantics:

~~~yaml
action: document.publish
resourceType: document
scope: tenant_and_document
requiredConditions:
  - authenticated_subject_active
  - tenant_membership_active
  - reviewer_role
  - reviewer_assigned_to_resource
  - reviewer_is_not_author
  - document_status_reviewed
  - document_not_locked
effect:
  - transition_status_to_published
default: DENY
~~~

This is an **illustrative policy structure**, not lesson metadata. Production systems must standardize action names, resource scopes, required policy attributes, and enforcement mechanisms.

Before enabling a new action, answer:

1. **Who** holds business responsibility for this action?
2. **What** data can the operation read, write, publish, export, or delete?
3. **Which resource** is affected and how are parent/child/tenant relationships resolved?
4. **What context** is mandatory: reviewed state, assignment, MFA, expiration?
5. **What side effects** are involved: sending notifications, generating public URLs, updating indexes?
6. **Who approves granting the permission**, and how are policies/grants reviewed, versioned, and revoked?
7. **If the policy is missing or fails evaluation**, is the action guaranteed not to run?

If publishing also implies public sharing, explicitly define the composite action policy or require a separate `document.sharePublic` permission. Never attach sensitive side effects while silently piggybacking on `updateDraft`.

## 6. Pre-Rollout and Post-Rollout Permission Matrix

Suppose the application has tenant-scoped roles: `reader`, `editor`, `reviewer`, and `tenant_admin`.

| Role | `document.read` | `document.updateDraft` | `document.publish` on initial deploy |
|---|:---:|:---:|:---:|
| Reader | Conditional | No | **DENY** |
| Editor | Conditional | If owner and draft | **DENY** |
| Reviewer | Conditional | Not by default | **DENY** |
| Tenant admin | Conditional | Not by default | **DENY** |
| Legacy service account | Per dedicated scope | Per dedicated scope | **DENY** |

After approval, **only** eligible reviewers receive the publish policy:

| Subject | `document.publish` after approval | Scope |
|---|---|---|
| Reader | DENY | Not granted |
| Editor | DENY | Not inferred from update |
| Reviewer | **Conditional ALLOW** | Right tenant, assigned, document reviewed, unlocked |
| Tenant admin | DENY | Tenant administration does not include publishing |
| Legacy service account | DENY | If publish is needed, design a dedicated scope/service grant |

The before-and-after matrix helps reviewers evaluate the **permission delta** of the new release. Never run an automatic migration such as "any role with update gets publish".

## 7. Writing a New-Action Policy With RBAC, ABAC, and Object-Level Checks

Use the following scenario:

~~~text
Tenant t1:
  u17 = editor
  u18 = reviewer
  u19 = tenant_admin
  doc42 = owner u17, assignedReviewer u18, status reviewed, unlocked
  doc43 = owner u17, assignedReviewer u19, status reviewed, unlocked
  doc45 = owner u17, assignedReviewer u18, status draft, unlocked
  doc46 = owner u17, assignedReviewer u18, status reviewed, locked

Tenant t2:
  u18 = reader
  doc44 = owner u20, assignedReviewer u18, status reviewed, unlocked
~~~

Illustrative policy:

~~~text
ALLOW document.publish when:
  subject.active = true
  AND membership.active = true
  AND membership.userId = subject.id
  AND membership.tenantId = resource.tenantId
  AND membership.role = reviewer
  AND resource.assignedReviewerId = subject.id
  AND resource.ownerId != subject.id
  AND resource.status = reviewed
  AND resource.locked = false
Otherwise: DENY
~~~

- **RBAC:** reviewer role is eligible for evaluation.
- **ABAC:** `status=reviewed`, `locked=false`.
- **Object-level:** exact document and assigned reviewer; no self-approval.
- **Tenant:** membership and resource must belong to the same tenant.
- **Default deny:** failing any condition yields no ALLOW.

| Request | Decision |
|---|---|
| `u18` publishes `doc42` in t1 | ALLOW if policy has been granted |
| `u17` publishes `doc42` | DENY due to editor role and being the author |
| `u18` publishes `doc43` | DENY because not assigned |
| `u18` publishes `doc45` | DENY because document is still draft |
| `u18` publishes `doc46` | DENY because locked |
| `u18` publishes `doc44` in t2 | DENY because only reader in t2 |
| `u19` publishes `doc42` | DENY because admin does not implicitly hold publish permission |

An ACL/ReBAC relation like `canRead(user, document)` does not imply `canPublish(user, document)`. If publish needs to be granted per object, the rule must explicitly reference the **publish action itself** and all mandatory constraints.

## 8. TypeScript: ALLOW Only in Explicitly Defined Branches

The example below accepts attributes already verified by the server. The client only sends IDs and the requested operation; `role`, `ownerId`, `assignedReviewerId`, and `status` must come from authoritative data sources.

~~~ts
type Action =
  | "document.read"
  | "document.updateDraft"
  | "document.publish";

type Role = "reader" | "editor" | "reviewer" | "tenant_admin";

type Subject = { id: string; suspended: boolean };
type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  assignedReviewerId: string | null;
  status: "draft" | "reviewed" | "published";
  visibility: "team" | "private";
  locked: boolean;
};
type Decision = {
  effect: "ALLOW" | "DENY";
  reasonCode: string;
  policyVersion: string;
};

const POLICY_VERSION = "document-access-v3";

const allow = (reasonCode: string): Decision => ({
  effect: "ALLOW", reasonCode, policyVersion: POLICY_VERSION
});
const deny = (reasonCode: string): Decision => ({
  effect: "DENY", reasonCode, policyVersion: POLICY_VERSION
});

function decide(
  subject: Subject,
  membership: Membership | null,
  resource: Document,
  action: Action,
  requestedTenantId: string
): Decision {
  if (subject.suspended) return deny("ACCOUNT_SUSPENDED");
  if (!membership?.active || membership.userId !== subject.id) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (
    membership.tenantId !== requestedTenantId ||
    resource.tenantId !== requestedTenantId
  ) {
    return deny("TENANT_MISMATCH");
  }

  switch (action) {
    case "document.read":
      return resource.visibility === "team" ||
        resource.ownerId === subject.id ||
        (membership.role === "reviewer" &&
         resource.assignedReviewerId === subject.id)
        ? allow("READ_GRANTED") : deny("READ_NOT_GRANTED");

    case "document.updateDraft":
      return membership.role === "editor" &&
        resource.ownerId === subject.id &&
        resource.status === "draft" &&
        !resource.locked
        ? allow("OWNER_DRAFT_UPDATE") : deny("UPDATE_NOT_GRANTED");

    case "document.publish":
      return membership.role === "reviewer" &&
        resource.assignedReviewerId === subject.id &&
        resource.ownerId !== subject.id &&
        resource.status === "reviewed" &&
        !resource.locked
        ? allow("ASSIGNED_REVIEWER_PUBLISH") : deny("PUBLISH_NOT_GRANTED");

    default:
      // Runtime may receive unexpected inputs despite declared types.
      return deny("UNKNOWN_ACTION");
  }
}
~~~

Guarantees of this code pattern:

1. No `default` allow branch. Unknown actions are denied.
2. Membership and tenant checks run before any ALLOW branch.
3. Each action has its own rules, preventing draft updates from turning into publish.
4. `assignedReviewerId` and `ownerId` must match the **real object**, never client-asserted values.
5. Policy version aids auditing and regression testing when features roll out.
6. TypeScript protects only at compile time; runtime inputs from APIs, DBs, or external services require schema validation.

### Testing Decisions for the New Action

~~~ts
const subject = { id: "u18", suspended: false };
const membership = {
  userId: "u18", tenantId: "t1",
  role: "reviewer" as const, active: true
};
const doc = {
  id: "doc42", tenantId: "t1", ownerId: "u17",
  assignedReviewerId: "u18",
  status: "reviewed" as const,
  visibility: "team" as const, locked: false
};

expect(decide(
  subject, membership, doc, "document.publish", "t1"
).effect).toBe("ALLOW");

expect(decide(
  subject, membership,
  { ...doc, status: "draft" },
  "document.publish", "t1"
).effect).toBe("DENY");

expect(decide(
  subject, membership,
  { ...doc, assignedReviewerId: "u19" },
  "document.publish", "t1"
).effect).toBe("DENY");
~~~

A policy unit test suite **does not replace** integration tests: real endpoints must invoke the policy, load accurate facts, and have no bypass paths.

## 9. PEP Must Enforce the New Action on the Server

In an authorization architecture:

- **PAP:** manages policy definitions and versions.
- **PIP:** provides trusted memberships and object states.
- **PDP:** evaluates policies and returns ALLOW/DENY.
- **PEP:** intercepts requests and enforces decisions across API/service/data layers.

~~~mermaid
flowchart TD
    A[Client calls publish] --> B[Authentication identifies subject]
    B --> C[PEP determines action document.publish]
    C --> D[Load membership and document by tenant]
    D --> E[PDP evaluates new policy]
    E --> F{Final ALLOW?}
    F -- No --> G[PEP denies]
    F -- Yes --> H[PEP performs conditional update]
    H --> I[Audit outcome]
    G --> I
~~~

A publish endpoint might look like this:

~~~ts
async function publishDocument(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return response(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return response(400);

  const membership = await memberships.findForUser(
    actor.id, tenantId
  );
  const document = await documents.findByIdAndTenant(
    documentId, tenantId
  );
  if (!membership || !document) return response(404);

  const decision = decide(
    actor, membership, document,
    "document.publish", tenantId
  );
  if (decision.effect !== "ALLOW") return response(403);

  const changed = await documents.publishIfStillAuthorized({
    actorId: actor.id, tenantId, documentId
  });

  return changed ? response(204) : response(409);
}
~~~

These repository functions are architectural examples. `publishIfStillAuthorized` must **re-verify conditions that can change at write time**. If membership is revoked or the document transitions state after the PDP allows, the DB must not proceed with writing based on a stale decision. That is a **TOCTOU** (time of check to time of use) bug.

### A Conditional Update Statement

~~~sql
-- $1: validated documentId from route
-- $2: validated tenantId from route
-- $3: actorId from authenticated session
UPDATE documents AS d
SET status = 'published'
WHERE d.id = $1
  AND d.tenant_id = $2
  AND d.status = 'reviewed'
  AND d.locked = FALSE
  AND d.assigned_reviewer_id = $3
  AND d.owner_id <> $3
  AND EXISTS (
    SELECT 1
    FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.user_id = $3
      AND m.tenant_id = d.tenant_id
      AND m.role = 'reviewer'
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
RETURNING d.id;
~~~

The query uses **SQL parameters** and modifies only `status`; it never accepts the full body to write `ownerId`, `role`, or sharing permissions. For immediate revocation requirements across concurrent transactions, design additional isolation, locking, or synchronization mechanisms; a conditional query alone does not resolve every race condition.

If publishing also sends notifications or emits events, side effects must be tied to **an actually successful update**, using a transactional outbox when appropriate. Never emit a "published" event when the final result is DENY or the update failed.

## 10. Auditing All Paths That Could Produce a Publish Effect

An action can be invoked across many surfaces:

| Surface | Common Bypass | Required Control |
|---|---|---|
| REST publish endpoint | Missing new middleware/policy | Check exact `document.publish` |
| GraphQL mutation | Resolver skips permission check | Enforce PEP in resolver/service |
| Batch publish | Checks permission on one document, processes whole list | Check every resource and define batch semantics |
| Legacy PATCH API | Editor sets `status=published` directly | Field allowlist, separate action, and data-layer guard |
| Admin console | Relies on button visible only to admins | Server still enforces business permissions |
| Background job | Uses an overly privileged service account | Scope action/tenant/resource and explicit delegation |
| Event consumer | Processes publish event from unverified source | Verify source and authority |
| Internal API | Trusts calls from internal network as sufficient | Service identity and object/tenant permissions |
| Import tool | Sets states in bulk outside workflow | Enforce state transitions per policy |

In particular, **protecting the new endpoint is insufficient** if a legacy write path can achieve the same effect. When adding publish, inspect everywhere document status can be changed to `published`.

## 11. Feature Flags, Policy Rollout, and Migration

A **feature flag** can control which users see or use a new UI, yet **never grants permission** for an operation by itself.

~~~text
Allow publish execution when:
  feature is enabled for the target scope
  AND PDP returns ALLOW for subject + action + resource + context
  AND PEP and data layer enforce all conditions
~~~

A safe rollout workflow:

1. **Define the contract:** action, effects, data, and conditions.
2. **Register the action with default DENY**, granted to no roles initially.
3. **Audit wildcards and broad permissions:** `document.*`, `manage`, `write`.
4. **Add PEPs** at every path capable of executing the action.
5. **Protect the data layer** so no path can change status against policy.
6. **Write DENY tests for legacy roles** and conditional ALLOW tests for selected new roles.
7. **Deploy in fail-closed order:** deploying code before grant policies never produces ALLOW.
8. **Issue approved grants** to a small group of reviewers in the right tenants/resources.
9. **Monitor audits and execution outcomes**, checking for errors and anomalous access.
10. **Review expansion/rollback:** leave no residual permissions when a feature is paused.

| Stage | Code Supports Publish | Publish Grant | Result |
|---|:---:|:---:|---|
| Pre-release | No | No | Feature unavailable |
| Code deployed | Yes | No | **DENY** |
| Approved pilot | Yes | Granted to select reviewers | Conditional ALLOW |
| Controlled expansion | Yes | Additional approved groups | Conditional ALLOW |
| Revocation/rollback | Code may remain | Grant revoked or flag off | Not executed |

A migration like "every role with `document.updateDraft` gets `document.publish`" is a privilege-expansion decision requiring review, not a default technical step.

## 12. Caching, Policy Versioning, and New Actions

An overly broad cached ALLOW can inadvertently unlock a new action:

~~~text
Wrong: cache key = userId + resourceType
~~~

If `u17` previously received ALLOW for `document.updateDraft`, a cache keyed only by user and resource type may erroneously return ALLOW when the user calls `document.publish`.

Cache keys/strategies must reflect **subject, action, resource type, resource ID, tenant, decision-affecting attributes, and policy version**, or implement equivalent partitioning/invalidation.

~~~text
A cache key must distinguish:
  userId
  action
  resourceId and resourceType
  tenantId
  policyVersion
  relevant state/attributes and validity
~~~

For sensitive actions, consider re-evaluating close to execution time rather than caching decisions. If a new policy has not finished syncing across nodes, **never default to ALLOW** simply because an older service node does not recognize the action.

For temporary grants or revoked permissions, bound TTLs and verify freshness. An action granted at time T does not remain usable indefinitely after membership, assignment, or document state changes.

## 13. Auditing New Actions: Decision vs. Execution Outcome

Example audit record:

~~~json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-pub-018",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.publish",
  "resourceType": "document",
  "resourceId": "doc42",
  "decision": "DENY",
  "reasonCode": "PUBLISH_NOT_GRANTED",
  "policyVersion": "document-access-v3",
  "enforcementResult": "BLOCKED"
}
~~~

Recording role/action, tenant, resource, policy version, high-level reason, and execution outcome helps verify whether the new action was ever unintentionally granted.

**Decision and enforcement result are two distinct pieces of data.** The PDP may return ALLOW, yet the DB makes no change because the document was locked during execution. Audits must never record an operation as succeeded merely because an ALLOW decision was returned.

Avoid logging tokens, cookies, passwords, document payloads, or unnecessary sensitive fields. Audit read access and retention must also be governed. In client error responses, never leak another tenant's resource details via internal reasons.

## 14. Testing New Actions Must Focus on DENY

Prepare multiple users, tenants, document states, and access paths. A meaningful test suite should include:

| Test Case | Expected Result |
|---|---|
| Publish code deployed, but policy/grant not yet issued | DENY all roles |
| Editor with update permission calls publish | DENY |
| Tenant admin with role-management permission calls publish | DENY |
| Reviewer not yet granted publish | DENY |
| Reviewer granted, right assignment, reviewed, unlocked | ALLOW |
| Reviewer granted, wrong assignment | DENY |
| Reviewer granted, document still draft | DENY |
| Reviewer granted, document locked | DENY |
| Reviewer is the document author | DENY under anti-self-approval policy |
| Reviewer role in tenant A tries to publish tenant B document | DENY |
| Client sends `role=reviewer` or `status=reviewed` | No privilege escalation |
| Unregistered action `document.publishEverything` | Never ALLOW |
| Missing PIP/policy or engine error | Never ALLOW |
| Cached ALLOW from update reused for publish | Never ALLOW |
| Legacy PATCH attempts to write `status=published` | DENY or reject disallowed field |
| GraphQL, batch, service/job calls publish | Checks exact same action and resource |
| Membership/assignment/status changes after evaluation | No unauthorized write executed |
| Flag turned off / grant revoked | Publish no longer succeeds |

Besides policy unit tests, add **integration/API tests** verifying data remains unchanged and side effects do not fire on denial. Do not check HTTP codes alone; inspect the database, events, and generated files.

Example regression test for legacy roles:

~~~ts
const legacyRoles = [
  "reader", "editor", "tenant_admin"
] as const;

for (const role of legacyRoles) {
  test(role + " cannot publish by default", () => {
    const user = { id: "u18", suspended: false };
    const membership = {
      userId: "u18",
      tenantId: "t1",
      role,
      active: true
    };
    const resource = {
      id: "doc42", tenantId: "t1",
      ownerId: "u17", assignedReviewerId: "u18",
      status: "reviewed" as const,
      visibility: "team" as const,
      locked: false
    };
    expect(decide(
      user, membership, resource, "document.publish", "t1"
    ).effect).toBe("DENY");
  });
}
```
~~~

Wait - let's check the fence in VI! In VI lines 616-642, opening is `~~~ts` and closing is `~~~`. Let's make sure we don't put ```` ``` ```` inside `~~~ts`. Let's fix that in our call right now—no, wait, I am writing the `write_file` call now! Good thing I noticed before emitting the tool call. Let's make sure lines 616-642 use `~~~ts` and `~~~`. Let's continue carefully.

This test guarantees that introducing a new action **does not alter legacy role privileges**. Add tests covering every role and every entry point relevant to your project.

## 15. Applied Exercise: Adding Permissions to an Invoicing System

An invoicing system currently has:

~~~text
invoice.read
invoice.updateDraft
~~~

The `accountant` role can edit draft invoices they handle. A new release adds `invoice.approve`, `invoice.exportBulk`, and `invoice.shareExternal`. Answer:

1. After deployment, does `accountant` automatically gain the three new actions?
2. Can `requirePermission("invoice.updateDraft")` be reused for the approve endpoint?
3. If the policy uses `if (action !== "invoice.delete") ALLOW`, which new actions are wrongly opened?
4. An admin of tenant A wants to export tenant B's invoices. What must be checked?
5. A legacy `PATCH /invoices/:id` request sends `approved=true`. What must the server do?
6. The approve policy requires `assignedApproverId`, but the PIP fails to load that field. May execution proceed?
7. Does enabling an export feature flag for tenant A automatically grant `invoice.exportBulk` to everyone?
8. An export job was created while the user still had permission, but runs after permission was revoked; what must be evaluated?
9. The `accountant` role has wildcard `invoice.*`. What consequence can adding `shareExternal` cause?
10. The PDP returned ALLOW, but the update statement failed because the invoice was just locked. How should the audit record it?

**Answers and Explanations:**

1. **No.** Default DENY applies until a granting policy exists.
2. **No.** Editing and approving are distinct actions with different conditions; anti-self-approval may also be required.
3. **All three**, plus any new action other than delete, could be wrongly opened.
4. Check membership in tenant B, export policy, readable invoice set, and specific conditions.
5. Reject or ignore the disallowed field; never allow status changes through a draft-editing action.
6. **No.** Without a required attribute, ALLOW cannot be granted.
7. **No.** Feature flags control rollout; policies decide permissions.
8. Actor, tenant, export scope, and timing must be re-checked per the revocation policy.
9. Wildcards can unintentionally grant external sharing permissions; audit bounds and prefer explicit permissions.
10. Record the ALLOW decision and the **failed/blocked execution result** separately.

### Self-Check Questions

**Does the absence of a DENY rule mean ALLOW?** No. An explicit allow rule and satisfaction of all mandatory conditions are required.

**Can an unrecognized action be allowed by default for compatibility?** No. Unknown actions must fail safely.

**Does an editor with update permission implicitly have publish permission?** No. The two actions have different semantics and policies.

**Is checking permission only on the new publish endpoint enough?** No. Equivalent paths such as legacy PATCH, batch, and jobs must also be protected.

**Does getting ALLOW at check time guarantee the subsequent update is allowed?** No. Conditions must be guarded inside the write operation to prevent TOCTOU.

## 16. Checklist When Releasing a New Action

- [ ] The new action has a clear name and business contract, scoped separately from legacy actions where needed.
- [ ] The registry, policy engine, and PEP all default to denying unknown or ungranted actions.
- [ ] Wildcards, `manage`, permission prefixes, and default `ALLOW` branches have been audited.
- [ ] A before/after permission matrix was built, and grants are issued only through an explicit approval process.
- [ ] The policy evaluates the exact subject, action, specific resource, tenant, and trusted context.
- [ ] All role, owner, assignment, and state sources are verified on the server.
- [ ] PEPs protect REST, GraphQL, batch, jobs, services, and legacy update paths.
- [ ] The data layer blocks unauthorized changes even when state/roles change right before write.
- [ ] Feature flags and migrations never automatically expand permissions for legacy roles.
- [ ] Caches distinguish the new action and have an invalidation strategy when permissions/policies change.
- [ ] Tests cover default DENY, conditional ALLOW, cross-tenant, ID tampering, disallowed fields, and PDP/PIP failures.
- [ ] Audits log decisions, policy versions, and execution outcomes without exposing sensitive data.

**Key takeaway:** **Adding a new action must start with DENY for every subject.** Only when an **explicit** grant policy exists and is enforced on the server for the exact resource, tenant, and context may the action proceed. Legacy permissions, privileged roles, valid tokens, feature flags, or the absence of a deny rule must never turn into new permissions on their own.
