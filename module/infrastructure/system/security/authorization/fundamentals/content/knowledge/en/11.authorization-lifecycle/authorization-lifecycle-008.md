# Changing Policy in the Authorization Lifecycle

A company has a rule: **Managers may approve pending invoices in their tenant**. After an audit, the security team discovers Managers can approve invoices they created themselves. The company adds a **separation of duties** rule: creators cannot self-approve. Engineering updates a rule and pushes it to production, yet some APIs still run the old version, a worker runs off cached decisions, and another tenant might configure a broader allow rule. "Editing a policy" is therefore never just changing a single conditional line.

**Changing policy** is the activity of governing, verifying, and putting a **new version of authorization rules** into effect, while ensuring valid requests continue to be processed within intended bounds and unauthorized requests are not executed. In the authorization lifecycle, policy changes touch **rules**, **Permit/Deny decisions**, **attribute data**, **enforcement points**, **time-based validity**, **auditing**, and **permission revocation**.

This lesson belongs to the **Authorization lifecycle** chapter of module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Topics follow the **subject – action – resource – context** model and apply to RBAC, ABAC, object-level permissions, tenants, and server-side services.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **policy definition changes** from changes to **role assignments, memberships, owners, or sharing relationships**; explain why both can alter effective permissions.
2. Describe the policy change lifecycle: proposal, impact analysis, drafting, testing, review/approval, publishing, activation, observation, and retirement/adjustment.
3. Design policies with explicit subject, action, resource, context, tenant scope, and Permit/Deny combining order.
4. Read a **decision diff** between two versions, identifying **Deny → Permit** and **Permit → Deny** shifts and their respective risks.
5. Explain the roles of PAP, PDP, PIP, and PEP in governing, distributing, and enforcing a new policy.
6. Choose safe release strategies when multiple PDPs run across instances with decision caches and changing attribute sources.
7. Write test cases for RBAC, ABAC, ownership, tenant, collections, consistency, and system failures.
8. Design audits, rollbacks, or roll-forwards when a policy causes unintended access or blocks valid workflows.

## 2. What Does Changing Policy Mean to Change?

A **policy** describes when the system permits or denies an **action** on a **resource** by a **subject**, considering attributes and context. It may be stored as source code, DSL, config files, policy tables, or a dedicated engine.

An initial invoice approval policy:

> Permit `invoice:approve` if subject has permission `invoice:approve:tenant`, invoice belongs to the same tenant, and status is pending.

The next version adds:

> Deny `invoice:approve` if `invoice.createdBy` matches `subject.userId`, even if subject holds approval permission.

Given the same request, two versions can yield different outcomes:

| Request | Policy v12 | Policy v13 | Explanation |
|---|---|---|---|
| Manager T-ALPHA approves colleague's pending invoice | Permit | Permit | Valid behavior preserved |
| Manager T-ALPHA self-approves pending invoice | Permit | Deny | New separation of duties rule |
| Manager T-ALPHA approves invoice in T-BETA | Deny | Deny | Tenant boundary unchanged |
| User lacking approve permission | Deny | Deny | No grant |
| Manager approves already paid invoice | Deny | Deny | Status condition preserved |

**The goal of a change** is not simply making new tests PASS. The goal is shifting the exact intended set of decisions without opening out-of-scope access or blocking approved business activity.

### 2.1. Distinguishing Policy Definition from Policy Data

Both types of change affect authorization, yet have different lifecycles.

| Change Type | Example | Common Change Source | Requires Publishing New Policy? |
|---|---|---|---|
| **Policy definition** | Forbid self-approval; add `status=pending` check | PAP, Policy-as-Code, rule config | Usually yes |
| **Role/permission assignment** | Assign Approver role to U-17 in T-ALPHA | IAM, role admin tool | Not necessarily |
| **Tenant membership** | U-17 leaves tenant T-ALPHA | Org directory, membership store | Not necessarily |
| **Object ownership** | Transfer owner of Document D-101 | Business application | Not necessarily |
| **Sharing relationship** | Revoke U-29's read access to D-101 | ACL/relationship table | Not necessarily |
| **ABAC attributes** | Resource moves from draft to approved | Business database, PIP | Not necessarily |
| **New API action** | Add `invoice:export` | Product team and policy owner | Requires reviewing/updating rule scope |

**Policy definition** changes may happen less often yet carry broad blast radius. **Policy data** changes occur continuously during business operations. Both require controls, auditing, and the ability to **revoke effective access** within committed SLAs.

For example, changing a sharing relationship does not require publishing v14 if the active policy already states "shared users may read". Yet a cached Permit from before the share was revoked can still leak data if not invalidated.

### 2.2. Authentication Does Not Replace Policy Changes

An unexpired token or valid login session establishes identity; it **does not lock user permissions in place until the token expires**. If policy v13 newly forbids self-approval, holding a token minted during v12 is no excuse to keep allowing it.

Authorization checks can fetch permissions at request time, use short-lived signed claims, or use caches; every option must define explicit validity and revocation rules. New policies must be evaluated against **how the system actually fetches permission data**, not just by editing config files.

## 3. Reasons Policies Need to Change

| Requirement Source | Example | Risk If Patched Hastily |
|---|---|---|
| **New business feature** | Add `project:archive` for Project Managers | Accidentally granting across all tenants or projects |
| **Security risk** | Block users from reading confidential docs without clearance | Another API path still allows reading |
| **Access incident** | Discovered IDOR/BOLA when swapping `documentId` | Patching one endpoint while forgetting list/export |
| **Internal compliance** | Separate invoice creator and approver | Denial rule accidentally blocks read access too |
| **Reorganization** | Changing roles/groups and project admin rights | Old roles stay valid or required rights break |
| **Multi-tenant** | Adding a new tenant with custom data bounds | Tenant-admin interpreted as global-admin |
| **Operational hardening** | Splitting read and export permissions | Export worker still uses all-powerful credentials |
| **Policy bug fix** | Fixing a miscompared ABAC condition | Unintended decision diff |

Not every change is "adding a Permit". You may need to add an **explicit Deny**, narrow an action, adjust ownership checks, or split an overly broad permission into specialized ones.

Every requirement should be phrased as **observable expected behavior**. For example:

> A Manager in the exact tenant, holding `invoice:approve`, may only approve pending invoices created by someone else; all other cases are denied and produce no UPDATE.

This description is much easier to test than "tighten Manager permissions".

## 4. Architecture Involved in the Policy Change Lifecycle

To keep changes controlled, separate the **policy management path** from the **request processing path**.

| Component | Responsibility | Watchpoints When Changing Policy |
|---|---|---|
| **PAP (Policy Administration Point)** | Authors, reviews, approves, versions, and publishes policies | Approved release must bind to exact content/hash |
| **Policy store / distribution** | Stores immutable artifacts and active states of policies | Distribute reliably; never load corrupted artifacts |
| **PDP (Policy Decision Point)** | Evaluates policies for subject/action/resource/context | Loads exact version, handles errors and rule combining |
| **PIP (Policy Information Point)** | Supplies roles, tenant memberships, owners, states, and attributes | Fresh values, trusted sources, validity windows |
| **PEP (Policy Enforcement Point)** | Checks and enforces Permit/Deny at APIs/services/workers | Never skip checks across any access path |
| **Audit/monitoring** | Traces who changed what and which runtime decision used which version | Detects policy drift, unintended opens, or false denies |

~~~mermaid
flowchart TD
    A["Change request"] --> B["PAP: draft + review + test"]
    B --> C["Immutable policy artifact v13"]
    C --> D["Controlled publish/activate"]
    D --> E["PDP loads and verifies v13"]
    F["PIP: role, owner, tenant, status"] --> E
    G["AuthN-verified request"] --> H["PEP at API/worker"]
    H -->|"subject/action/resource/context"| E
    E -->|"Permit/Deny/Indeterminate"| H
    H --> I{"Valid Permit?"}
    I -- "Yes" --> J["Execute exact action"]
    I -- "No" --> K["Block; write appropriate audit"]
~~~

The PAP does not need to be called on every request. Many systems embed PDPs inside services or sidecars evaluating loaded policies. Therefore, **PAP reporting a successful publish does not mean every PDP/PEP is already running the new policy**.

### 4.1. PEP Is Where the Security Boundary Is Enforced

Hiding an "Approve" button in the UI helps UX, yet does not protect the API. New rules must execute at write endpoints, domain services, GraphQL mutations, worker jobs, and any access path capable of mutating invoices.

A policy returning Deny properly while the PEP still executes an UPDATE or enqueues a job before asking the PDP is a critical flaw. Testing must observe **actual side effects**, not just UI messages.

### 4.2. PIP and Policy May Update at Different Cadences

Policy v13 might load completely while the PIP still returns **createdBy** or memberships from a stale cache. In that case, decisions can still be wrong. The change lifecycle must specify synchronization and freshness requirements for every attribute affecting authorization.

## 5. Preparing a Verifiable Change Request

A policy change request should contain at least:

| Field | Content to Document | Example |
|---|---|---|
| **Change ID / owner** | Change identifier and accountable team | AUTHZ-427 / Billing Security |
| **Business intent** | Goal and rationale | Prevent self-approval of invoices |
| **Subject scope** | Affected users, workloads, roles, or attributes | Approvers within tenant |
| **Action scope** | Specific operations | `invoice:approve` |
| **Resource scope** | Object type, instance, or collection | Invoices in current tenant |
| **Context** | State, tenant, environment, timing | pending, production |
| **Before → after** | Expected Permit/Deny shifts | Self-approval changes Permit → Deny |
| **Guardrails** | Boundaries that must not relax | No cross-tenant; no approving paid |
| **Risk/impact** | Affected workflows and rollback feasibility | Pending jobs, approval APIs |
| **Acceptance tests** | Cases proving expected behavior | Matrix in testing section |
| **Approval/deployment** | Reviewers, timing, rollout method | Security review + canary |

A request like "give team A more permissions" is insufficient. Specify permissions on **which resource, in which tenant, for which action**, who approves, and which scenarios must remain Denied.

### 5.1. Analyzing Effective Permissions Before Editing

Verify how the targeted access is currently controlled:

- RBAC: which role grants the permission?
- ABAC: which subject, resource, and context attributes are checked?
- Relationships: which owner, project membership, or ACL gives Permit?
- Tenant boundary: which prohibition rules and boundaries are always mandatory?
- Policy combining: does explicit Deny beat Permit?
- PEP: which endpoints enforce the rule and which do not?
- Cache: how long do decisions, permissions, or policy bundles live?

If the root cause is actually an **accidental role assignment**, changing policy to block all Managers can cause unnecessary disruption. Identify the exact layer to change before releasing.

## 6. Safe Policy Change Lifecycle

A workflow can be described in these stages; organizations may combine steps, yet should not omit key controls.

| Stage | Activity | Exit Criteria |
|---|---|---|
| **1. Propose** | Capture goal, scope, owner, and risk | Verifiable change request |
| **2. Impact analysis** | Identify existing rules, resources/actions, tenants, and entry points | Before–after table documented |
| **3. Draft** | Create a new policy version; never mutate published artifacts | New version/hash, explicit target |
| **4. Static checks** | Validate schema, syntax, types, role/action references | Zero structural errors |
| **5. Decision testing** | Unit, negative, boundary, property, differential tests | All expected cases pass |
| **6. Review/approve** | Independent reviewer inspects diff and privilege widening/narrowing risks | Approval bound to exact artifact |
| **7. Publish** | Package immutably and distribute to approved environments | Artifact verified |
| **8. Activate/rollout** | Switch active pointer, canary, or phased rollout per plan | PDPs/PEPs running exact version |
| **9. Observe** | Monitor deny rates, errors, policy versions, and business metrics | No unexpected divergence |
| **10. Adjust/rollback/retire** | Fix version, roll forward, or safely revert | Audited with regression tests |

~~~mermaid
flowchart LR
    R["Change request"] --> D["Draft v13"]
    D --> T["Static + policy tests"]
    T --> G{"Review pass?"}
    G -- "No" --> D
    G -- "Yes" --> P["Immutable artifact"]
    P --> C["Shadow/canary"]
    C --> H{"Impact as expected?"}
    H -- "No" --> X["Halt, analyze, fix/safe rollback"]
    H -- "Yes" --> F["Rollout"]
    F --> O["Monitor + audit"]
~~~

### 6.1. Policy-as-Code

When storing policies as version-controlled files, a pull request should include:

- Diff of rules, combining algorithm, and target.
- Reason, scope, owner, and business impact.
- Tests for Permit/Deny/NotApplicable/Indeterminate.
- Tenant/object tests and missing-attribute tests.
- Comparison results between current and proposed policies.
- Review and approval from authorized reviewers.

**Merging code does not mean activating policy in production.** An explicit release step must deploy the approved artifact and confirm PDPs are running that version.

### 6.2. Separation of Duties

An author should not implicitly be able to draft, approve, and publish policies granting themselves elevated privileges. PAP administrative actions like **policy:draft**, **policy:test**, **policy:approve**, **policy:publish**, and **policy:rollback** must be constrained by environment, tenant, and policy set.

Publishing pipelines/runners should use dedicated **workload identities** with least privilege. A staging publisher must not implicitly activate production policies.

## 7. Example Policy v12 → v13: Adding Deny for Self-Approval

The YAML snippets below use an **illustrative language for explaining semantics**, not a valid config file for any specific policy engine. In practice, pick an engine/DSL and validate schemas, types, and missing-attribute rules.

### 7.1. Active Version v12

~~~yaml
policyId: invoice-approval
version: v12
target:
  resourceType: Invoice
  action: invoice:approve
combining: deny-overrides
defaultDecision: Deny
rules:
  - id: deny-cross-tenant
    effect: Deny
    when:
      - subject.activeTenantId != resource.tenantId

  - id: deny-not-pending
    effect: Deny
    when:
      - resource.status != pending

  - id: permit-approver
    effect: Permit
    when:
      - subject.permissions contains invoice:approve:tenant
      - subject.activeTenantId == resource.tenantId
      - resource.status == pending
~~~

### 7.2. Proposed Version v13

Keep all v12 rules, adding an **explicit Deny** scoped specifically to the approval action.

~~~yaml
policyId: invoice-approval
version: v13
target:
  resourceType: Invoice
  action: invoice:approve
combining: deny-overrides
defaultDecision: Deny
rules:
  - id: deny-cross-tenant
    effect: Deny
    when:
      - subject.activeTenantId != resource.tenantId

  - id: deny-not-pending
    effect: Deny
    when:
      - resource.status != pending

  - id: deny-self-approval
    effect: Deny
    when:
      - subject.userId == resource.createdBy

  - id: permit-approver
    effect: Permit
    when:
      - subject.permissions contains invoice:approve:tenant
      - subject.activeTenantId == resource.tenantId
      - resource.status == pending
~~~

**Important note:** The condition **`subject.userId == resource.createdBy`** must draw values from the authenticated principal and trusted invoice record. Never let clients send `createdBy` to bypass the rule.

If a rule spans a policy set containing multiple actions, use an **explicit target** so `deny-self-approval` does not accidentally block `invoice:read`, `invoice:list`, or other actions. In the example above, the target scopes strictly to **`invoice:approve`**.

### 7.3. Cases That Must Never Become Permit

- Manager in T-ALPHA must not approve invoices belonging to T-BETA.
- Approver must not approve invoices already paid.
- Export workload with valid credentials does not implicitly hold approve rights.
- User lacking `invoice:approve:tenant` must not approve even as owner.
- User who left the tenant or was suspended must not use cached old rights.
- If `createdBy` or `tenantId` cannot be read, never treat the deny condition as false to grant Permit.

**Deny by default** means without a valid Permit, nothing executes; an explicit deny rule can take precedence per the chosen combining algorithm.

## 8. Analyzing Decision Diff Before Release

Policy changes must be evaluated by **decision outcomes**, not text diffs alone. Flipping one condition from AND to OR can open thousands of resources with a one-word change.

### 8.1. Illustrative Decision Matrix

| # | Subject / Resource / Context | v12 | v13 | Intentional? |
|---|---|---|---|---|
| 1 | Approver same tenant, pending, created by colleague | Permit | Permit | Unchanged |
| 2 | Approver same tenant, pending, self-created | Permit | Deny | **Yes: target change** |
| 3 | Approver of T-ALPHA, invoice in T-BETA | Deny | Deny | Guardrail |
| 4 | Approver same tenant, paid invoice | Deny | Deny | Guardrail |
| 5 | User same tenant lacking approve permission | Deny | Deny | Guardrail |
| 6 | Disabled user still holding Approver role | Deny per base policy | Deny per base policy | Guardrail |
| 7 | `createdBy` unknown due to PIP error, other conditions valid | Permit in v12 (did not use `createdBy`) | Indeterminate, PEP does not execute | New attribute is required in v13 |

**Decision diffs** fall into:

- **Permit → Deny:** Permissions narrowed. Verify security intent and impact on valid users/jobs.
- **Deny → Permit:** Permissions widened. Inspect closely for unintended access to tenants, objects, or sensitive data.
- **Unchanged:** Still verify critical guardrails and related endpoints.
- **Indeterminate or error:** Distinguish evaluation failures from intentional Denies; never ignore them as "safer".

### 8.2. Simulation Does Not Replace Integration Testing

Running thousands of simulated inputs catches decision discrepancies, yet does not prove PEPs enforce accurately. Add API integration tests to ensure:

- No data is returned prior to authorization checks.
- No UPDATE or job enqueue occurs after Deny.
- List/search/export APIs do not widen permissions compared to detail endpoints.
- Request-supplied tenants never override server-verified tenants.
- Concurrent tasks never act on stale resource decisions.

### 8.3. Testing Missing Attributes

A `deny-self-approval` rule can be bypassed if `createdBy` is NULL and the engine evaluates the comparison to false. Explicitly specify missing required attribute behavior: **Indeterminate or equivalent Deny**, where PEP does not execute. Never fabricate a default value that produces Permit.

## 9. TypeScript Example: Representing Policies and Differential Testing

The snippet below illustrates a **pure decision function** and a simple test table, independent of frameworks. It deliberately separates **policy evaluation** from **API enforcement** so rules can be tested before publishing.

~~~ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type Subject = {
  id: string;
  activeTenantId: string;
  enabled: boolean;
  permissions: ReadonlySet<string>;
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string | null;
  status: "pending" | "approved" | "paid";
};

type Decision = {
  effect: Effect;
  reason: string;
  version: "v12" | "v13";
};

function decideApprove(
  subject: Subject,
  resource: Invoice,
  version: "v12" | "v13"
): Decision {
  const outcome = (effect: Effect, reason: string): Decision => ({
    effect, reason, version
  });

  // Missing required attributes cannot yield Permit.
  if (!subject.id || !subject.activeTenantId ||
      !resource.id || !resource.tenantId) {
    return outcome("Indeterminate", "MISSING_REQUIRED_ATTRIBUTE");
  }
  if (!subject.enabled) {
    return outcome("Deny", "SUBJECT_DISABLED");
  }
  if (subject.activeTenantId !== resource.tenantId) {
    return outcome("Deny", "TENANT_MISMATCH");
  }
  if (resource.status !== "pending") {
    return outcome("Deny", "INVOICE_NOT_PENDING");
  }
  if (!subject.permissions.has("invoice:approve:tenant")) {
    return outcome("Deny", "NO_APPROVE_PERMISSION");
  }

  // Rule changed in v13.
  if (version === "v13") {
    if (!resource.createdBy) {
      return outcome("Indeterminate", "CREATOR_UNKNOWN");
    }
    if (subject.id === resource.createdBy) {
      return outcome("Deny", "SELF_APPROVAL_FORBIDDEN");
    }
  }

  return outcome("Permit", "APPROVAL_ALLOWED");
}

const approver: Subject = {
  id: "U-17",
  activeTenantId: "T-ALPHA",
  enabled: true,
  permissions: new Set(["invoice:approve:tenant"]),
};

const invoice: Invoice = {
  id: "I-500",
  tenantId: "T-ALPHA",
  createdBy: "U-17",
  status: "pending",
};

const before = decideApprove(approver, invoice, "v12");
const after = decideApprove(approver, invoice, "v13");

console.assert(before.effect === "Permit");
console.assert(after.effect === "Deny");
console.assert(after.reason === "SELF_APPROVAL_FORBIDDEN");
~~~

**Limitations of this example:** `v12`/`v13` in this code only illustrate the impact of one rule. Real products may use a policy engine, PAP, PDP, PIP, and multi-policy combining. The function assumes membership was already verified and **Invoice** comes from a trusted source; never feed client request bodies as policy inputs.

For attributes required across both versions, validate thoroughly in both v12 and v13. Specifically, v12 must never be interpreted as allowing when tenant, role, state, or any baseline real-policy condition is missing.

### 9.1. Connecting the Decision Function to the PEP

The API must enforce policy on the server **per request** or per a safe cache contract. Example flow:

~~~text
POST /api/invoices/I-500/approve
  1. AuthN: extract authenticated principal.
  2. AuthZ: verify permission to invoke action invoice:approve.
  3. Resource lookup: load I-500 in verified tenant.
  4. PDP: decide on subject/action/I-500/context.
  5. Only on valid Permit: conditionally update status.
  6. Audit: principal, resource, tenant, action, effect, policyVersion.
~~~

Use **conditional UPDATE or transactions** to handle cases where the invoice flips from pending to paid, or owner/status changes right after checking. When role/membership permissions are revoked mid-flight, the system needs an appropriate validity policy and recheck mechanism. Checking only the invoice's version does not replace checking membership revocation.

## 10. Protecting Policy Approval and Publishing

A new policy can **grant or revoke permissions for many people**, making policy modification itself a privileged operation.

### 10.1. PAP Administrative Permissions Must Be Bounded

| Action | Typical Actor | Limits to Enforce |
|---|---|---|
| **policy:read** | Analysts, assigned reviewers | Read only permitted scope |
| **policy:draft** | Policy authors | Edit only drafts belonging to their team/tenant |
| **policy:test** | Authors or CI runners | Never read production data without authorization |
| **policy:approve** | Authorized reviewers | Bind approval to exact artifact/hash |
| **policy:publish** | Publishers/CI workloads | Only approved versions and permitted environments |
| **policy:activate** | Release controllers | Controlled active pointer switch |
| **policy:rollback** | Authorized operators | Only verified versions, with risk check |
| **policy:global-guardrails** | Security/platform owners | Tenant admins must never alter |

**Tenant admin T-ALPHA must never edit global policies to read T-BETA's resources.** The scope of policy-editing privileges is also subject/action/resource/context and must be enforced at the PAP backend, not just in the UI.

### 10.2. Immutable Releases

A reviewed artifact needs an unambiguous identifier:

~~~json
{
  "policyId": "invoice-approval",
  "version": "v13",
  "scope": "production",
  "contentHash": "sha256:<digest>",
  "approvedBy": "security-reviewer-2",
  "approvalRef": "AUTHZ-427",
  "state": "approved",
  "createdFromVersion": "v12"
}
~~~

This is sample data; `contentHash` is a placeholder. In reality, compute the hash from the **exact bytes published**, never trusting a client-submitted hash. Approved releases must not be edited in place: further changes create v14.

### 10.3. Concurrency-Controlled Activation

When two publishers deploy simultaneously, use **compare-and-set** or transactions to prevent a stale request from overwriting a newer version. If publishing emits events to PDPs, update the active pointer and write an outbox record in the same transaction.

~~~ts
type Activation = {
  policyId: string;
  expectedActiveVersion: string;
  nextVersion: string;
  environment: string;
};

async function activateApprovedPolicy(
  actorId: string,
  request: Activation
): Promise<boolean> {
  const release = await policyStore.getApprovedRelease(
    request.policyId,
    request.nextVersion
  );

  // Actor permissions, environment scope, hash, and approval
  // must be verified beforehand; this is an illustrative flow only.
  if (!release || !release.integrityVerified) return false;

  return policyStore.transaction(async (tx) => {
    const changed = await tx.compareAndSwapActiveVersion({
      policyId: request.policyId,
      environment: request.environment,
      expectedVersion: request.expectedActiveVersion,
      nextVersion: request.nextVersion,
    });
    if (!changed) return false;

    await tx.insertOutboxEvent({
      type: "POLICY_ACTIVATION",
      policyId: request.policyId,
      version: request.nextVersion,
      environment: request.environment,
      actorId,
    });
    return true;
  });
}
~~~

**Do not use this snippet directly as a complete publishing system.** You need authentication, actor authorization, post-approval artifact tampering protection, environment scope validation, real error/transaction handling, and auditing. An outbox guarantees state update and event persistence in one commit; **it does not guarantee every PDP has immediately loaded the new version**.

## 11. Rollout: From Active Version to Real Decisions

When policy v13 activates, PDPs may update at different times. Distinguish:

- **Approved version:** reviewed artifact.
- **Desired/active version:** version the PAP instructs the system to use.
- **Loaded version:** version currently resident in each PDP instance.
- **Evaluated version:** version that evaluated a specific request.
- **Cached decision version:** version that produced a reused decision when caching is enabled.

~~~mermaid
flowchart LR
    A["PAP: active v13"] --> B["Distributor"]
    B --> P1["PDP-1 loaded v13"]
    B --> P2["PDP-2 loaded v12"]
    P1 --> E1["PEP decides using v13"]
    P2 --> E2["Risk of stale Permit from v12"]
    P2 --> M["Version drift alert / isolate"]
~~~

This is **policy drift**: the system handles the same kind of request yet may produce divergent outcomes. When a new rule closes a critical vulnerability, an old PDP must not continue serving sensitive requests indefinitely.

### 11.1. Shadow Mode

Run v13 in parallel over sample requests or safely processed traffic, while **never letting shadow results replace the active policy**. The goal is observing which requests flip decisions, especially unexpected **Deny → Permit** transitions.

Data used in shadow mode must be protected; never send tokens, PII, or sensitive resource contents into unauthorized test environments.

### 11.2. Canary Rollout

Only a small percentage of PEPs/PDPs or a test environment/tenant runs the new version per an approved plan. Monitor decisions, policy errors, latency, and business impact.

**Exercise caution for critical vulnerability fixes:** Canary may be unsuitable if most traffic remains exposed under v12. Emergency gateway/PEP blocking or priority rollout per security requirements may be necessary. Rollout method must align with the **risk of the permission being opened or revoked**.

### 11.3. Verifying Version Adoption

PDPs should report `loadedVersion`, artifact verification status, and load timestamp. PEPs or infrastructure can require a **minimum policy version** for sensitive actions. If a PDP does not meet it, the PEP must not execute the action and should log an appropriate error.

A **Permit** response from a PDP running an older version than the minimum requirement is not an acceptable Permit for that request.

## 12. Caches, Tokens, Attributes, and Revocation Effectiveness

Changing a policy does not automatically erase cached results.

| Cache Component | Risk | Appropriate Control |
|---|---|---|
| **Policy bundle at PDP** | PDP evaluates v12 after PAP sets v13 | Version tracking, refresh, minimum version, TTL |
| **Permit decision at PEP** | User remains permitted after rule flipped to Deny | Cache keys and invalidation by version/scope |
| **Role/permission cache** | Revoked privileges persist | TTL, revocation events, or querying fresh source |
| **Tenant membership** | User removed from tenant keeps access | Never trust stale claims/caches past allowed window |
| **Owner/ACL cache** | User who lost relationship keeps reading object | Invalidate on object/relationship changes |
| **Resource status** | Approved document still gets edited | Check live status, conditional updates |
| **Search/export/report cache** | Data authorized under old policy still served | Scope by principal/tenant and refresh derived data |

### 12.1. Cache Keys Must Be Complete

If caching permission decisions, keys must incorporate **principal, action, resource, tenant, critical attributes, and policyVersion**. For example, a cached Permit for U-17 on D-101 must never be reused for U-29 or for action `document:delete` if it only applied to `document:read`.

Even a complete cache key is unsafe if a new membership or policy takes effect without invalidating the cache. For sensitive privileges, **disable Permit caching** or use very short TTLs, version checks, and active revocation.

### 12.2. Revocation Latency Must Be Specified

A system must state maximum propagation delays for:

- Global Deny changes.
- Admin role revocations.
- Tenant membership removals.
- Object share revocations.
- Workload identity disables.
- Disabling vulnerable policies or endpoints.

There is no universal safe number for all apps. If revocation targets cannot be met, temporarily **block sensitive actions** or apply appropriate PEP/DB protections instead of claiming changes take effect immediately.

### 12.3. JWTs and Expiration Are Not the Final Authority

A verified JWT may carry scopes/roles, yet the principal must still be evaluated against active policies and resource boundaries. If policy changes to forbid self-approval, users holding old tokens must not bypass the new rule. Distinguish **token valid for authentication** from **authorization Permit at request time**.

## 13. RBAC, ABAC, Resources, Tenants: Changing Policy Without Widening Access

Broader changes require checking more dimensions.

### 13.1. RBAC: Scoped Roles and Permissions

For instance, updating role **ProjectEditor** from **document:read** to also include **document:export**. Ask:

- Is export scoped to the project/tenant or system-wide?
- Does export include sensitive fields hidden from `document:read`?
- Which worker creates the file, and are the worker's permissions compatible?
- Does this permission propagate into inheriting roles?

A role-level grant can affect thousands of resources; test across at least two tenants and multiple object owners.

### 13.2. ABAC: Attribute-Based Conditions

For example, a new policy adds **`classification <= clearance`**. Define comparison types and ordering of classification levels, clearance data sources, missing-attribute behavior, and caching. Never interpret NULL as "public" if doing so opens access.

### 13.3. Object-Level Permissions

A policy "owners can edit" may change to "owners or collaborators can edit". Only Permit when the collaborator relationship is verified, matching exact object/tenant and action. Never trust a `collaboratorId` supplied by the request body.

### 13.4. Tenant and Global Guardrails

Tenant Admin T-ALPHA may be allowed to add rules for their employees, yet must never remove a global Deny preventing access to T-BETA. Policy combining must enforce this boundary; never let a tenant Permit beat a global Deny simply by appearing earlier in a list.

### 13.5. List, Search, Export, Bulk, and Background Jobs

A new policy may change single-item read permissions while list APIs still query with old filters. Check:

- Do detail APIs share the same permission semantics as collections for equivalent data?
- Do COUNT, filters, facets, and autocomplete leak forbidden resources?
- Does export enforce the same or stricter scope?
- Do bulk updates check every resource and handle atomic/partial behavior consistently?
- Under which effective policy do workers run previously queued jobs?

Every access path needs a PEP or equivalent control. Never fix one endpoint and assume the policy applies system-wide.

## 14. Fail-Safe Handling When Publishing or Evaluating Fails

Policy changes can cause policy load errors, type errors, PIP unavailability, or PDP timeouts. Distinguish:

| Outcome | Meaning | PEP Behavior |
|---|---|---|
| **Permit** | Valid decision with matching version/scope | May execute if remaining conditions hold |
| **Deny** | Policy actively denies | Do not execute, typically 403 |
| **NotApplicable** | Rule does not apply or no grant exists | Continue combining; if no final Permit, deny |
| **Indeterminate** | Unable to evaluate due to data/policy error | Do not execute, log error |
| **PDP unavailable** | No trustworthy decision before deadline | Do not execute, typically transient error like 503 |
| **Stale policy version** | PDP running version below effectiveness requirements | Reject Permit for actions requiring newer version |

**Fail closed** means never executing actions without a trustworthy Permit. It does not require reporting every failure as "user lacks permission". Returning `403` for Deny and `503/500` appropriately for evaluation faults helps operations diagnose issues while keeping resources protected.

### 14.1. Last-Known-Good Policies Have Limits

When a new policy errors, systems may retain an older verified **last-known-good** policy, but only if consistent with version, TTL, risk, and revocation contracts. If the older policy still allows an operation just banned due to a critical vulnerability, it cannot blindly remain active for sensitive actions.

**Rollback does not guarantee absolute safety.** Reverting to v12 to fix a v13 bug may re-open self-approval. Sometimes a **v14 roll-forward** preserving critical deny rules while fixing false denials is better.

### 14.2. Permissions and State Can Change Mid-Flight

The PDP might Permit while an invoice is pending; immediately afterward the invoice becomes paid. The API must verify conditions on update via transactions or conditional UPDATEs to prevent TOCTOU. Likewise, memberships and ownership can change; design re-checking per risk requirements.

## 15. Auditing and Monitoring After Changes

Monitor two distinct event streams:

### 15.1. Auditing Policy Changes

A change record should capture:

| Field | Example | Meaning |
|---|---|---|
| changeId | AUTHZ-427 | Change request |
| policyId | invoice-approval | Affected policy |
| oldVersion/newVersion | v12/v13 | Prior and new versions |
| contentHash | sha256:... | Verified contents |
| author/reviewer/publisher | U-11/U-22/publisher-svc | Who drafted, reviewed, published |
| targetScope | production | Environment, tenant, policy set |
| decisionDiff | self-approval: Permit → Deny | Expected impact |
| approvalTime/activationTime | Standardized timestamps | Trace sequence |
| rolloutResult | active/partial/rolled-back | Actual status |

Never trust a client-populated **`approvedBy`**. Governance systems must record the actor from the authenticated principal and bind approval to the exact artifact/hash.

### 15.2. Auditing Runtime Decisions

~~~json
{
  "principalId": "U-17",
  "action": "invoice:approve",
  "resourceType": "Invoice",
  "resourceId": "I-500",
  "tenantId": "T-ALPHA",
  "decision": "Deny",
  "reasonCode": "SELF_APPROVAL_FORBIDDEN",
  "policyId": "invoice-approval",
  "policyVersion": "v13",
  "requestId": "req-88f3"
}
~~~

Runtime audits should specify the **actual evaluated version**, never logging the PAP's `activeVersion` if the PDP has not loaded it yet. When using fallbacks or cached decisions, log decision source and validity; never log access tokens or unnecessary sensitive contents.

### 15.3. Useful Metrics

- Permit/Deny/Indeterminate rates by action and policy.
- Decision discrepancies between v12/v13 during shadow evaluation.
- Count of PDPs on old versions, propagation latency, and artifact load failures.
- 403/503 rates, PDP timeouts, and PIP errors.
- Blocked export/approval jobs or backlog growth post-rollout.
- Revoked admin roles or share links still producing cached Permits.
- Impact across distinct tenants, within permitted observability bounds.

Increased Denies after v13 may be **completely intentional** because self-approval is blocked; correlate by action, `reasonCode`, and use cases rather than assuming a bug. Conversely, new Denies on public document reads signal an overly broad target rule.

## 16. Policy Change Lifecycle Test Matrix

Assume the invoice policy v12 → v13 from section 7. Tenants **T-ALPHA** and **T-BETA**, two Managers **U-17** and **U-29**, pending/paid invoices, two PDP replicas, and APIs/workers consuming the policy.

| # | Test Scenario | Expectation |
|---|---|---|
| 1 | Unauthenticated user calls approval API | Do not execute; appropriate auth response |
| 2 | Manager same tenant approves colleague's pending invoice | Permit in v12 and v13 |
| 3 | Manager self-approves pending invoice | Permit in v12; Deny in v13 per change |
| 4 | Manager T-ALPHA approves invoice in T-BETA | Deny in both versions |
| 5 | User lacking `invoice:approve:tenant` | Deny in both versions |
| 6 | Manager approves paid invoice | Deny in both versions |
| 7 | Principal disabled yet still holds permission | Must not Permit per guardrails |
| 8 | Missing `resource.createdBy` when evaluating v13 | Do not Permit; error/Indeterminate or equivalent Deny |
| 9 | Policy v13 has syntax error | Do not publish malformed artifact |
| 10 | Action typo `invoice:aproove` in rule | Caught by schema/lint/tests |
| 11 | Self-approval rule accidentally matches `invoice:read` | Tests catch out-of-scope Deny |
| 12 | Global Deny and tenant Permit both match | Global guardrail is never bypassed |
| 13 | Tenant admin T-ALPHA tries to edit T-BETA policy | Denied |
| 14 | Author self-approves when policy requires independent reviewer | Denied |
| 15 | Staging publisher activates production policy | Denied |
| 16 | Artifact contents modified post-approval | Integrity/hash check fails |
| 17 | Two competing activations | Compare-and-set/transaction prevents silent overwrite |
| 18 | PDP-1 loads v13, PDP-2 stays on v12 | Drift detected, handled per risk level |
| 19 | PDP loads artifact lacking valid hash/signature | Artifact rejected |
| 20 | PEP receives Permit v12 when action requires minimum v13 | Do not execute |
| 21 | Cached Permit v12 on self-approval request | Rejected once v13 must be in effect |
| 22 | User removed from tenant membership | No Permit from stale membership beyond contract |
| 23 | Document/Invoice changes owner or status mid-flight | No update thanks to current-state check |
| 24 | PIP fails to return `creatorId` when v13 requires it | Do not open access, log error |
| 25 | PDP timeout during rollout | Fail closed; zero side effects |
| 26 | GET list/export still uses old scope | Integration test catches discrepancy |
| 27 | GraphQL mutation bypasses policy | E2E test catches bypass path |
| 28 | Worker processes job created before v13 | Follows designed job-effectiveness policy, never stale rights |
| 29 | API returns 403 yet DB approved the invoice | Test fails; zero side effects required |
| 30 | Canary returns unexpected Denies for valid use case | Observe/investigate before wide rollout |
| 31 | Rollback v13 → v12 could re-open self-approval | Risk review required, no blind rollback |
| 32 | Audit of a post-rollout Deny | Actual `policyVersion = v13`, accurate reason |
| 33 | Audit of publish | Captures actor, approval, hash, old/new version, scope |
| 34 | Policy v14 fixes a v13 bug while keeping `deny-self-approval` | Regression test preserves guardrail |

Testing must check more than **Permit/Deny** outputs from the policy engine. Verify **HTTP status, payloads, database state, collection rows, exported files, queues/jobs, caches, and audits**. For any case lacking a valid Permit, sensitive operation invocations must be **0**, unless policy defines a separate authorized workflow.

### 16.1. Input-Driven Test Suite

~~~text
case                                  v12       v13       accepted change
same-tenant, other creator, pending   Permit    Permit    no
same-tenant, self creator, pending    Permit    Deny      yes
cross-tenant, pending                 Deny      Deny      no
same-tenant, paid                     Deny      Deny      no
no approval permission                Deny      Deny      no
creator unknown in v13                policy-defined error; never auto-Permit
~~~

Run the same fixture set against both versions, collect the **decision diff**, and classify every difference as **approved** or **anomaly requiring investigation**.

## 17. Practice Scenario

A SaaS platform currently uses policy v20:

> Tenant Admins may export all documents belonging to their tenant.

A customer asks to allow exporting only **internal** documents by default; **confidential** documents must require an additional **`document:export:confidential`** permission. The engineering team creates v21 yet runs into issues:

- Detail APIs use v21, while the export endpoint still calls policy v20.
- Workers cache tenant-level Permits from v20 for 60 minutes.
- PIP does not yet supply classification for some older documents.
- Tenant admins have a UI to create Permit rules that can bypass the classification check.
- A PDP replica in another region has not received v21 yet.

**Questions:**

1. Which parts are policy definition changes, and which are attribute data?
2. Which conditions are mandatory so v21 does not leak confidential docs?
3. Why must detail and export endpoints have separate tests?
4. How must documents missing classification be handled?
5. What must be invalidated or monitored during rollout?
6. If v21 breaks valid exports, should the team automatically roll back to v20?

**Suggested Answers:**

1. Classification/export rules are policy definitions; classification on each document is a resource attribute managed by data sources/PIP.
2. Require matching tenant, export permission, valid classification, and confidential only when holding the corresponding permission; global guardrails prevent tenant policies from overriding.
3. Export is a distinct action capable of returning multiple items/columns and running in workers; protecting detail reads does not guarantee protecting exports.
4. Never default NULL to internal; handle missing data per explicit policy and **never grant Permit for confidential when conditions cannot be verified**.
5. Refresh bundles, cached Permits, role/tenant memberships, job scopes, monitor PDP `loadedVersion`, and audit by `policyVersion`.
6. Never automatically roll back to v20 if v20 permits overly broad confidential exports. Roll forward a fixed version preserving protective rules while temporarily blocking un-evaluatable paths.

## 18. Policy Change Checklist

- [ ] Change request describes concrete behavior and has an assigned owner.
- [ ] Distinguishes policy definitions, role assignments, memberships, owners/ACLs, and ABAC attributes.
- [ ] Clearly defines subject, action, resource, tenant, context, and environment scope.
- [ ] Preserves default deny and global guardrails non-overridable by tenants.
- [ ] Combining rules for Permit/Deny/NotApplicable/Indeterminate are specified.
- [ ] New policy creates an immutable version and artifact; approval binds to exact content hash.
- [ ] Authors, reviewers, and publishers hold least-privilege PAP rights with separation of duties.
- [ ] Static checks, semantic tests, negative tests, and decision diffs have run.
- [ ] Any Deny → Permit changes are explicitly reviewed for unintended scope widening.
- [ ] Any Permit → Deny changes evaluate business impact and in-flight jobs.
- [ ] REST/GraphQL, list/count/search/export/bulk, and workers are appropriately tested.
- [ ] Shadow/canary/rollout planned per policy risk level.
- [ ] PDPs verify artifacts; active/loaded/evaluated versions are monitored.
- [ ] Caches for decisions, permissions, memberships, and derived data have invalidation mechanisms.
- [ ] Revocation timing requirements and stale Permit handling for sensitive actions are defined.
- [ ] On PDP/PIP errors or stale versions, PEPs reject untrustworthy Permits.
- [ ] APIs never read/return sensitive data or cause side effects before the final Permit.
- [ ] Audits cover both policy changes and runtime decisions.
- [ ] Rollback/roll-forward runbooks exist without re-opening old vulnerabilities.
- [ ] Post-release verification checks security cases and monitors anomalous metrics.

## Key Takeaways

**Changing policy is managing an intentional transformation of the authorization decision set**, not merely editing config. Define exact **subject – action – resource – context**, distinguish rule changes from permission data changes, review **decision diffs**, test Permit/Deny in both the policy engine and enforcement points, publish versioned artifacts, and monitor which version each PDP runs. Across RBAC, ABAC, object-level permissions, and tenants, every change must preserve safety boundaries, support revocation and auditing, and fail closed whenever a valid Permit is absent.
