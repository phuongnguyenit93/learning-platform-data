# Role Review: Reviewing Roles and Granted Permissions in RBAC

## 1. What Is a Role Review?

In **Role-Based Access Control (RBAC)**, a **role** is a set of permissions tied to a business responsibility or function, such as `viewer`, `editor`, `finance_approver`, or `tenant_admin`. Users are **assigned roles** within a defined scope; the system uses roles together with other conditions to decide which actions a user may perform on which resources.

A **role review** is a controlled activity that answers two groups of questions:

1. **Are role definitions still appropriate?** Which permissions does a role contain, and are there overly broad, unused, sensitive, or unintended inherited permissions?
2. **Are role assignments still valid?** Who holds the role, in which tenant/project, for what business reason, since when, and should it be retained or revoked?

For example, in a SaaS application, Bình used to be `editor` in tenant `T1` to edit reports. After moving to the audit team, Bình only needs `viewer` access. If the `editor@T1` binding remains, Bình holds excessive privileges even though every RBAC middleware component is operating accurately under the current configuration. Role review helps uncover and remediate that drift.

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, role review complements **subject – action – resource – context**, RBAC/ABAC, object-level and tenant authorization, server-side enforcement, policy management, auditing, and testing access vulnerabilities. **Review is not a one-time UI check; it is a process to verify and improve the system's real entitlement state.**

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **role definition review**, **role assignment review**, and **per-request authorization checks**.
2. Read a role–permission matrix and determine effective permissions across tenants, groups, inheritance, or exceptions.
3. Detect excessive permissions, stale role assignments, sensitive permissions, and *Separation of Duties (SoD)* conflicts.
4. Design a role review workflow with owners, reviewers, evidence, decisions, deadlines, and revocation execution steps.
5. Write test criteria proving that modifying a role or revoking a binding changed **actual server-side enforcement**, even with caches, ACLs, or supplemental policies.

## 2. Distinguishing Role Review from Related Activities

| Activity | Core Question | Outcome |
| --- | --- | --- |
| **Role design / role engineering** | Which roles should exist for the business? | Role catalog, structure, and planned permissions |
| **Role definition review** | Are the permissions inside each role still accurate? | Keep, modify, split, merge, or retire role |
| **Role assignment review / access certification** | Which subjects still need their assigned roles? | Retain, downgrade, revoke, re-scope, or request verification |
| **Authorization decision** | Should this request execute on this object? | `PERMIT`, `DENY`, or corresponding evaluation result |
| **Policy change management** | How are rule changes tested, approved, and released? | Approved policy/version, rollout, and rollback |
| **Audit** | Who changed permissions, what was decided, and when? | Traceability trail and control evidence |

**A reviewed role does not mean every request by its holder is permitted.** For example, an `editor` with `document:update-content` in `T1` can still be denied when editing someone else's document, a `published` document, or a document in `T2`.

Conversely, an API `DENY` does not replace role review. A role unused for three months still needs verification of whether it remains appropriate for the job, even if no unauthorized access was logged.

### Two Questions Must Always Go Together

```text
ROLE DEFINITION:
  editor@tenant -> document:read, document:update-content

ROLE BINDING:
  user:u17 -> editor in tenant:T1

EFFECTIVE AUTHORIZATION:
  can(u17, document:update-content, document:D42, context) ?
```

Role definitions and bindings are only **inputs** to authorization. The final decision may still depend on resource ID, ownership, ACLs, tenant, state, MFA, and supplemental policies.

## 3. Components to Review in an RBAC Model

A system may contain these entities:

| Component | Example | Review Questions |
| --- | --- | --- |
| **Role definition** | `finance_approver` | Are its business purpose and owner still clear? |
| **Permission** | `invoice:approve`, `invoice:export` | Which actions are truly needed, and which are sensitive? |
| **Role–permission mapping** | `finance_approver` → `invoice:approve` | Were new permissions added without review? |
| **Subject–role binding** | `u17` → `finance_approver@T1` | Does the subject still need access in `T1`? |
| **Scope** | Tenant `T1`, project `P8`, global | Do privileges exceed job scope? |
| **Role hierarchy** | `lead` inherits `agent` | Do inherited permissions expand beyond intent? |
| **Group/IdP mapping** | IAM group → application role | Where did the binding originate? Where must revocation happen? |
| **Temporal grant** | Emergency role until end of day | Did the role expire as scheduled? |
| **Constraints** | MFA, SoD, no cross-tenant access | Are constraints enforced when needed? |
| **Ownership and audit** | Role owner, approver, grant ticket | Who is accountable for explaining and certifying? |

In particular, **a binding should be understood as a scoped relation**:

```text
(subjectId, roleId, scopeType, scopeId, grantedBy, grantedAt, expiresAt)

Example:
  (u17, editor, tenant, T1, admin-T1, 2026-06-01, null)
```

Never interpret an `editor@T1` binding as `editor` across the entire platform. If a truly global role exists, it must be a distinct scope with a dedicated owner and stronger approval requirements.

### Assigned Roles Differ from Effective Access

Suppose the `analyst` role directly carries `report:read`, while a `report-specialists` group grants `report:export`. Reading only the primary role assignment table misses effective export capability. Therefore, account for:

- Direct role assignments, group/SSO/IdP assignments, SCIM sync, or inherited roles.
- ACLs or per-object share relationships if the system combines RBAC with ReBAC/ABAC.
- Permissions attached directly to accounts, service account privileges, delegations, or break-glass access.
- Policy conditions that narrow runtime execution, such as tenant, owner, `draft` state, or MFA.

Not every source is a pure RBAC role binding. **Review reports should state clearly whether access comes from a role, ACL, group, or another policy**, rather than merging them in ways that mislead auditors.

## 4. When Should Role Reviews Be Conducted?

No single cadence fits every system. Frequency and depth should reflect action sensitivity, subject type, and organizational change rate.

| Trigger | Example | What to Inspect |
| --- | --- | --- |
| **Periodic** | Scheduled review of sensitive privileges | Access still needed, owner still valid |
| **Personnel changes** | Team transfer, offboarding, contract end | Revoke or downgrade roles and related grants |
| **Duty changes** | Support agent moves to auditor | Should old permissions be removed? |
| **Policy/role changes** | `document:export` added to `editor` | Should current role holders legitimately gain the new permission? |
| **Tenant creation/split** | Data migrated to a new tenant | Are binding scopes still accurate? |
| **Incidents or anomalies** | Bulk role grants, after-hours admin activity | Re-evaluate and remediate urgently |
| **Privileged/emergency roles** | `platform_admin`, `break_glass` | Expiration, MFA, approval, post-use audit |
| **Machine accounts and integrations** | Job using an unneeded service principal | Scope, keys/credentials, technical owner, expiration |

**Do not wait for a periodic review to handle offboarding or emergency revocations.** Identity lifecycle controls (joiner–mover–leaver) and account disabling must act proactively per organizational policy; periodic review is an additional detective layer.

## 5. Preparing Data: Building an Explainable Entitlement Snapshot

For reviewers to decide accurately, show them **effective access**, not just role names. A minimal review package should include:

1. **Subject:** ID, account type, department/owner, active status, contract end date if applicable.
2. **Binding:** role, tenant/project scope, grant source, grantor, grant date, expiration date, reason, and ticket.
3. **Permissions:** actions/resource types granted via the role, inherited rights, and sensitivity.
4. **Supporting evidence:** last-used or permitted usage telemetry, job changes, and SoD conflict alerts.
5. **Runtime conditions:** tenant/object boundaries, MFA, state, ACLs, and policies narrowing or supplementing access.
6. **Versioning:** snapshot timestamp, policy/role version, and upstream group-mapping source.

Sensitive fields such as private resource lists, HR records, or audit details must be **restricted to authorized reviewers**. A reviewer for tenant `T1` must not see users or role bindings of tenant `T2` just by sharing a review screen.

### Why Capture Snapshots and Track Freshness?

Suppose a reviewer starts a review campaign on day `D1`, and before they approve on `D7`, an `export` permission is added to the role. If the screen shows only the role name from `D1`, clicking "retain role" may unintentionally preserve a **new permission** the reviewer never saw.

Record the **revision or digest of role definitions and bindings**, highlight diffs, and require re-review when permission scope expands materially. Recording "approved" without knowing which permission set the reviewer inspected produces weak audit evidence.

## 6. Reviewing Role Definitions: Is a Role Overly Broad?

### 6.1. Start from Duties, Not from Names

A role named `manager` does not automatically need every administrative permission. The role owner must describe **permitted duties** and justify how each permission supports them.

Example:

| Permission | `support_agent` | `support_lead` | Review Questions |
| --- | --- | --- | --- |
| `ticket:read` | Yes, assigned tickets | Yes, same-tenant tickets | Are object/tenant scopes clear? |
| `ticket:update-description` | Yes, assigned `open` tickets | Yes, same-tenant `open` tickets | Are sensitive fields restricted? |
| `ticket:assign` | No | Yes | Must assignees be tenant members? |
| `ticket:close` | No | Yes with workflow conditions | Are approvals or state checks required? |
| `ticket:export` | No | Not yet | Is export a separate sensitive action or bundled into read? |
| `user:manage-role` | No | No | Is there a privilege escalation path via roles? |

A role with several hundred permissions is not necessarily wrong, provided **every permission links back to a justified duty**. Conversely, proliferating tiny ownerless roles raises review cost and operational mistakes.

### 6.2. Reviewing the Role Hierarchy

In hierarchical RBAC, senior roles can inherit permissions from junior roles. Example:

```mermaid
flowchart BT
    Viewer["viewer: ticket:read"] --> Agent["agent: update-description"]
    Agent --> Lead["lead: assign / close"]
    Lead --> Admin["tenant_admin: manage-settings"]
```

This diagram is an **illustrative model**: each higher role inherits lower permissions under the chosen convention. Adding `ticket:export` to `viewer` may grant that new permission to **every role above it**. Reviews must inspect permissions **after inheritance expansion**, not solely direct permissions. Architectures may pick a different hierarchy or omit inheritance altogether; never infer inheritance from role names.

### 6.3. Splitting, Merging, and Retiring Roles

Common signals:

- **Overprivileged role:** a group needs `report:read`, yet the role includes `report:export` and `report:delete`.
- **Duplicate roles:** two roles share identical permissions and scopes under different names without distinct purposes.
- **Ownerless role:** nobody can confirm why its permissions still exist.
- **Legacy service permissions:** an API was retired while its permissions remain unmanaged.
- **Role explosion:** a dedicated role is created per user, hindering certification and consistent policy updates.

Recommended actions include splitting `report_reader` and `report_exporter`, enforcing object/context rules via supplemental policy, merging duplicate roles, and retiring unused roles **after impact assessment**. Never delete permissions still serving vital workflows without a migration plan.

## 7. Reviewing Role Assignments: Who Still Needs Access?

Every binding should receive an explicit decision. A review table might look like:

| Subject | Role/Scope | Original Justification | Current Observation | Conclusion |
| --- | --- | --- | --- | --- |
| `u17` | `editor@T1` | Drafting Team A reports | Moved to audit department | Downgrade to appropriate read role after verification |
| `u24` | `finance_approver@T1` | Invoice approval | Still a valid approver | Retain, with owner confirmation |
| `u31` | `tenant_admin@T2` | Short-term incident response | Emergency window expired | Revoke or expire immediately per policy |
| `svc-export` | `report_exporter@T1` | Report export job | Job active; clear owner | Retain with controlled scope and credentials |
| `u40` | `viewer@T1` | Project access | No current owner or justification found | Investigate with decision deadline |

**Do not use "last access timestamp" as the sole signal to auto-revoke:** an account may hold rarely used yet critical seasonal privileges, or telemetry may be incomplete. Usage telemetry assists reviewers; it does not replace verifying business need and risk.

### Decisions Should Have Explicit States

- **Retain:** confirm the role is still needed in its current scope, recording certifier and evidence.
- **Revoke:** remove the role binding or narrow scope; verify completion at the authoritative source.
- **Modify:** switch to a reviewed role, permission set, or scope.
- **Investigate:** require verifying the owner or business need by a deadline; never treat "sent an email" as a completed decision.
- **Escalate:** special privileges, global roles, SoD conflicts, or lack of an eligible approver.

Business workflows may use different state names, yet **review decision and change execution remain two separate events**. `REVOKE_APPROVED` does not mean access has actually been revoked.

## 8. Separation of Duties (SoD) and Dangerous Permission Combinations

**SoD** reduces the risk of one subject completing steps that require independent oversight, such as **creating a vendor** and **approving payouts**.

| Scenario | Conflict | Control Direction |
| --- | --- | --- |
| `vendor:create` + `payment:approve` | Could create a fake vendor and approve payment | Separate roles or require independent approval |
| `invoice:create` + `invoice:approve-own` | Self-approve an invoice they created | ABAC: forbid approving resources created by oneself |
| `policy:edit` + `policy:publish` | Edit and publish authorization rules unilaterally | Separate author/approver/publisher for sensitive changes |
| `user:grant-admin` + `audit:delete` | Elevate privileges and erase tracks | Restrict/lock log deletion, separate privileges |
| `report:export` + tenant-wide confidential read | Bulk extract data beyond need | Dedicated role, MFA, time limits, and auditing |

**Static SoD** prevents assigning conflicting roles or permissions simultaneously to the same subject. **Dynamic SoD** lets a subject hold multiple roles while prohibiting conflicting actions within **the same workflow, session, or resource**, such as preventing an invoice creator from approving that same invoice.

Role reviews must distinguish:

1. **Entitlement-layer conflicts:** does the subject currently hold both dangerous roles?
2. **Behavioral conflicts:** can the subject execute both steps on the same object?
3. **Compensating controls:** if roles cannot be split, are independent approvals, object limits, audits, or MFA in place?

Looking only at role names `creator` and `approver` misses access coming from groups or inheritance. Nor should two permissions be labeled globally toxic in every business case: maintain a **conflict matrix approved by owners and security**.

## 9. Role Sensitivity, Scope, and Privileged Access

Not every binding needs the same review rigor. For example:

| Illustrative Risk Tier | Characteristics | Appropriate Review |
| --- | --- | --- |
| **Standard** | `viewer@T1` on low-sensitivity internal data | Owner confirms business need and scope |
| **High** | `report_exporter`, `invoice_approver`, roles on restricted data | Reviewer with business understanding plus MFA/SoD checks |
| **Very High** | `tenant_admin`, `policy_publisher`, `security_admin` | Independent approval, strict scope, time-bound, and audit checks |
| **Emergency** | `break_glass` with broad short-term privileges | Expiration, active monitoring, and post-incident review |

This illustrates **risk-based tiering**, not mandatory cycles or tiers for every organization. Internal policy should define certification windows, overdue handling, and requirements for each privilege tier.

### The "Admin Is Admin" Trap

`tenant_admin@T1` has authority only in `T1` in a standard SaaS model. When multi-tenant administration is needed, define a dedicated controlled role/scope rather than writing:

```ts
// WRONG: matching role name without binding tenant/resource/action.
if (subject.role === "admin") return true;
```

Even highly privileged roles may require extra policies for operations like `export-restricted`, `manage-policy`, `transfer-ownership`, or `delete-audit-record`.

## 10. End-to-End Role Review Workflow: From Preparation to Verified Revocation

A review workflow can follow these steps:

```mermaid
flowchart TD
    A["Define scope and owners"] --> B["Capture snapshot of roles / bindings / effective permissions"]
    B --> C["Classify by risk and SoD"]
    C --> D["Send evidence to authorized reviewers"]
    D --> E{"Review decision"}
    E -->|Retain| F["Record reason, version, and certification expiry"]
    E -->|Downgrade / Revoke| G["Create approved entitlement change"]
    E -->|Unclear| H["Investigate and escalate by deadline"]
    G --> I["Execute at authoritative source"]
    I --> J["Re-read effective access and verify PEP"]
    J --> K["Log audit + close finding"]
    F --> K
    H --> D
```

### Step 1: Define Scope

Select tenants, systems, role sets, and subject groups. In multi-tenant systems, reviewers must see **only tenants they oversee**, unless validly authorized for platform-wide reviews.

### Step 2: Capture a Verified Snapshot

Gather role definitions, direct/inherited permissions, bindings, group/IdP origins, and attributes affecting effective privileges. Timestamp and version the snapshot so reviewers know precisely what they examined.

### Step 3: Assess Risk and Assign Reviewers

Role owners evaluate permissions; business managers or data owners confirm who still needs each role; security reviews sensitive privileges and SoD. **Never let a person self-certify their own privileged access** when policy requires independent oversight.

### Step 4: Record Evidence-Backed Decisions

For every binding, store decision, reviewer, reason, timestamp, snapshot version, remediation deadline, and change ticket. Bulk decisions are valid only if the reviewer visibly inspected **all bindings and permissions** in that batch.

### Step 5: Execute Changes at the Source of Truth

If access comes from an IdP group, revoke it **in that group** or the authoritative binding mechanism; deleting only an app-local mirror risks re-provisioning on the next sync. If assigned directly in the tenant, update the binding in the authoritative store under change controls.

### Step 6: Verify Effectiveness and Close the Finding

Re-read bindings/permissions, verify caches and sessions against revocation SLAs, test key actions through the PEP, and log outcomes. Never close a finding just because a revocation job was queued without verifying application.

### Step 7: Track Overdue Items and Continuously Improve

Items marked "investigate," ownerless accounts, global roles, and privileged grants cannot linger indefinitely. Enforce deadlines/escalation, and run urgent revocations independently of scheduled campaigns.

## 11. Running Example: Reviewing Roles in a Multi-Tenant Ticketing System

Suppose an app has `agent`, `lead`, `auditor`, and `tenant_admin`. Tickets have `tenantId`, `assigneeId`, `status`, and `classification`.

Business rules:

- `agent` may view and edit descriptions of `internal`, `open` tickets assigned to them in the verified tenant.
- `lead` may assign `open` tickets to users with active membership in the same tenant; `restricted` tickets require MFA.
- `auditor` reads tenant tickets per policy yet has **no** edit or assign permissions.
- `tenant_admin` manages memberships in their own tenant and never becomes `platform_admin`.

### Pre-Review Snapshot

| Subject | Binding in Snapshot | Current Duties | Finding |
| --- | --- | --- | --- |
| An | `agent@T1` | Supports T1 tickets | Appropriate if object-level checks hold |
| Bình | `lead@T1` | Moved to T1 audit | Likely overprivileged; change to `auditor@T1` |
| Chi | `tenant_admin@T1` | Still T1 admin | Retain if owner confirms and MFA/audit pass |
| Dũng | `agent@T1`, `agent@T2` | Works only on T2 | Verify and likely revoke `agent@T1` |
| `svc-sync` | `tenant_admin@T1` | Only syncs ticket data | Admin privilege too broad; design dedicated service role |

### Remediation Plan

1. **Bình:** confirm job transfer; grant the new appropriate role through workflow and revoke `lead@T1`. Verify `ticket:assign` is not retained via another group or ACL.
2. **Dũng:** if no duties remain in T1, revoke the binding at the proper grant source; keep `agent@T2` without wiping all of the user's roles.
3. **`svc-sync`:** identify minimal required actions; create a restricted technical role, migrate the job, and test before revoking old privileges.
4. **Chi:** inspect the `tenant_admin` definition; if `ticket:export-restricted` was recently added, review impact rather than silently accepting expanded inheritance.

### Why Role Review Does Not Replace Object-Level Policy

After Bình is switched to `auditor@T1`, a request to read ticket `K42` still requires:

```text
subject: Binh, active auditor@T1 membership
action: ticket:read
resource: K42 with real tenantId/status/classification
context: activeTenantId=T1, MFA as required

PEP proceeds only if PDP returns a valid final PERMIT.
```

**Never permit access** based on "Bình passed role review." Role privileges are an input; server-side resource and context checks remain mandatory.

## 12. TypeScript Example: Detecting Findings in a Role Snapshot

The snippet below only **detects candidates needing review**; it does not grant or revoke privileges itself. It shows why roles, scopes, grant sources, and SoD must be represented explicitly.

```ts
type Role = "agent" | "lead" | "auditor" | "tenant_admin";
type Scope = { kind: "tenant"; tenantId: string };

type RoleBinding = {
  id: string;
  subjectId: string;
  role: Role;
  scope: Scope;
  active: boolean;
  source: "direct" | "idp-group";
  grantedAt: string;
  expiresAt: string | null;
};

type RoleDefinition = {
  name: Role;
  permissions: ReadonlySet<string>;
  revision: number;
};

type ReviewFinding = {
  bindingId: string;
  kind: "EXPIRED" | "INACTIVE" | "SENSITIVE_ROLE" | "ROLE_UNMAPPED";
  details: string;
};

const sensitiveRoles = new Set<Role>(["tenant_admin"]);

function inspectBindings(
  bindings: readonly RoleBinding[],
  definitions: ReadonlyMap<Role, RoleDefinition>,
  evaluatedAt: Date,
): ReviewFinding[] {
  const findings: ReviewFinding[] = [];

  for (const binding of bindings) {
    if (!binding.active) {
      findings.push({
        bindingId: binding.id,
        kind: "INACTIVE",
        details: "Binding is no longer active; verify sync state",
      });
    }
    if (binding.expiresAt !== null) {
      const expiry = Date.parse(binding.expiresAt);
      // Malformed timestamps should also be caught at source data validation.
      if (!Number.isFinite(expiry)) {
        findings.push({
          bindingId: binding.id,
          kind: "ROLE_UNMAPPED",
          details: "Invalid expiration date; data remediation required",
        });
      } else if (expiry <= evaluatedAt.getTime()) {
        findings.push({
          bindingId: binding.id,
          kind: "EXPIRED",
          details: "Binding has expired; verify actual revocation",
        });
      }
    }
    if (!definitions.has(binding.role)) {
      findings.push({
        bindingId: binding.id,
        kind: "ROLE_UNMAPPED",
        details: "Role definition missing from snapshot",
      });
    }
    if (binding.active && sensitiveRoles.has(binding.role)) {
      findings.push({
        bindingId: binding.id,
        kind: "SENSITIVE_ROLE",
        details: "Sensitive role requires authorized reviewer certification",
      });
    }
  }
  return findings;
}
```

In production, split `ROLE_UNMAPPED` into distinct finding codes for schema/timestamp errors. The sample merges them for brevity. **A finding is a signal requiring action or verification**, not a runtime `DENY` decision by itself. Expired or invalid role bindings must also be **rejected by the PEP/PDP at authorization time**, without waiting for a review campaign to spot them.

### Checking Role–Permissions and Inherited Access

If role definitions use a hierarchy, the review logic must compute **effective permissions** after expanding inheritance, then compare against an approved business *baseline*. Prevent undetected inheritance cycles (`role A` inherits `B`, `B` inherits `A`). When `deny` rules or ABAC conditions exist, the permission set reflects only **potential action capabilities**, not unconditional access to every object.

Illustrative pseudocode:

```text
effectivePermissions(role) =
  directPermissions(role)
  UNION effectivePermissions(parentRole) along valid hierarchy

finding when:
  permission is not in approved baseline
  OR role lacks a valid owner
  OR binding is expired / wrong scope / unjustified
  OR effective permissions create an SoD conflict

review finding -> decision -> execution -> verify real access
```

## 13. Illustrative Query to Prepare Review Data

SQL example loading bindings and role metadata **within a server-verified tenant**:

```sql
-- Illustrative custom database schema.
-- :verified_tenant_id must never come directly from a client header.
SELECT
    rb.id AS binding_id,
    rb.user_id,
    rb.role_id,
    rb.tenant_id,
    rb.grant_source,
    rb.granted_at,
    rb.expires_at,
    rb.active,
    rd.revision AS role_revision,
    rd.owner_id AS role_owner_id
FROM role_bindings AS rb
JOIN role_definitions AS rd
  ON rd.id = rb.role_id
WHERE rb.tenant_id = :verified_tenant_id
ORDER BY rb.role_id, rb.user_id;
```

**This is a review reporting query, not a complete authorization check.** The server must verify the reviewer is permitted to view bindings for this tenant. Queries should also account for missing role definitions (e.g., via outer joins to spot orphaned bindings), group/IdP bindings, hierarchies, HR status, and ACLs if the product uses them.

Crucially, when a reviewer approves revocation, the system must **apply it at the origin** (`grant_source`) and verify effective access afterward. Do not delete only a synced copy and assume the revocation will stick.

## 14. Executing Role Changes Safely with Auditing

Role review can lead to **direct privilege modifications**. The approve/revoke actions themselves are sensitive operations requiring separate authorization.

| Admin Action | Minimum Required Conditions |
| --- | --- |
| `role-review:view` | Reviewer has delegated scope; no cross-tenant data leaked |
| `role-review:certify` | Reviewer holds proper authority and sees current snapshot/version |
| `role-binding:revoke` | Actor is permitted to revoke in scope; binding genuinely belongs to that scope |
| `role-definition:update` | Actor holds policy admin rights, with risk-based review/version/diff |
| `role-definition:publish` | Approved version only, matching digest and release scope |

### Revoking a Binding Under Concurrent Updates

If a reviewer approves revoking binding `b17`, yet someone modified that binding's scope or role after the snapshot, never blindly execute "delete by ID." Use **expected revision** and verified scope:

```sql
UPDATE role_bindings
SET active = FALSE,
    revision = revision + 1
WHERE id = :binding_id
  AND tenant_id = :verified_tenant_id
  AND revision = :expected_revision
  AND active = TRUE
RETURNING id, user_id, role_id, tenant_id, revision;
```

This statement **does not replace the caller's authorization check**; the API must confirm the caller has authority to revoke that binding. If no row updates, investigate the conflict or inactive state rather than **unconditionally reporting success**.

When applying multiple role changes, define transaction/all-or-nothing vs. partial-result semantics, idempotency, IdP sources, caches, and revocation windows. A revoked role can stay effective in old sessions/tokens unless the authentication and caching layers refresh appropriately.

## 15. Review Evidence, Auditing, and Operational Metrics

To make reviews auditable, retain **two evidence trails**:

1. **Decision evidence:** which reviewer, authorized for which scope, inspected which snapshot/role revision, made what decision, why, and when.
2. **Remediation evidence:** which change job/ticket ran, whether the authoritative source update succeeded or failed, when, and what effective access remained afterward.

Internal log example:

```json
{
  "event": "role_review.decision",
  "campaignId": "review-2026-Q4",
  "bindingId": "b17",
  "subjectId": "u17",
  "role": "lead",
  "scope": { "kind": "tenant", "id": "T1" },
  "roleRevision": 5,
  "decision": "REVOKE",
  "reviewerId": "manager-9",
  "reasonCode": "job-function-changed",
  "remediationStatus": "PENDING"
}
```

`PENDING` shows **the decision was recorded while revocation has not yet been verified**. Emit a closing event once remediation finishes. Never log access tokens, IdP secrets, sensitive document contents, or unnecessary HR data.

Metrics to distinguish:

| Metric | Meaning | Interpretation Warning |
| --- | --- | --- |
| % bindings reviewed on time | Campaign completion coverage | Does not prove privileges were actually fixed |
| % findings requiring revocation | Signal of potential excess access | Campaigns with different scopes/samples cannot be compared directly |
| Time from decision to effective revocation | Remediation effectiveness | Measure against **effective access**, not command dispatch |
| Ownerless privileged grants | Accountability gap | Prioritize by sensitivity tier |
| Unresolved SoD conflicts | Conflicting privilege risk | Distinguish real conflicts from controlled exceptions |
| `DENY → PERMIT` shifts in updated roles | Privilege expansion on publish | Must be reviewed explicitly, never inferred from role name |

Specifically, **"100% review completed" does not mean "100% excess access removed"**: verify pending revocations, multi-source grants, and access persisting in caches or sessions.

## 16. Testing Matrix for Role Review and Revocation

Test both **the review UI/workflow** and **actual access after remediation**.

| Scenario | Expected Result |
| --- | --- |
| T1 reviewer requests viewing T2 bindings | Denied; no T2 users disclosed |
| Regular user calls `role-review:certify` API | Blocked on the server |
| Reviewer self-approves sensitive privileges when SoD requires independence | Denied or routed to another approver |
| Reviewer approves binding from stale snapshot after permissions were added | Requires re-review or flags diff per policy |
| Role lacks owner or permission lacks clear purpose | Generates finding; not auto-certified |
| Binding granted via IdP group | Revoked at authoritative source; not re-added by sync |
| Binding expired while session retains cached `PERMIT` | PEP/PDP denies past configured revocation window |
| User holds `editor@T2` and loses `editor@T1` | Retains valid T2 access; loses T1 access |
| `lead` role inherits `agent` permissions | Review displays inherited permissions too |
| Role hierarchy has a cycle or broken definition | Blocks publishing flawed structure; raises error |
| Subject holds two roles creating an SoD conflict | Flagged and handled per approved rule |
| `REVOKE` decision while execution job fails | Finding stays open, alerts and schedules retry |
| Revoke API called with binding ID from another tenant | Does not alter other tenant's role bindings |
| Binding revision changed before revocation | Conditional update does not overwrite newer edit |
| Role revoked while an ACL still grants the same permission | **Effective access** report reflects remaining ACL privilege |
| Role definition updated to add `export` permission | Diff reviewed across all affected bindings |
| Service account holds ownerless global role | Escalated by risk; never retained by default |
| API, GraphQL, file download, background job use revoked access | Enforcement rejects stale entitlements per policy |

### Invariants to Prove

```text
Review scoped to tenant T1
  => Never views or modifies bindings belonging solely to T2.

Binding revoked at authoritative source
  => Never used to produce new PERMITs
     outside approved consistency/revocation bounds.

Review decision = REVOKE
  => Remediation never marked COMPLETED
     until effective access is verified.

Role definition changes
  => Impact on all affected bindings is evaluated.
```

Use table-driven tests, property-based testing, and integration tests against IAM/PIP, PDP, live APIs, caches, and queues. Checking only the role-binding table is insufficient if tokens or ACLs still allow the action.

## 17. Common Mistakes When Conducting Role Reviews

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Listing only role names | Hides actual and inherited permissions | Display effective permissions and grant provenance |
| Assuming a role applies globally | Cross-tenant/project privilege bleed | Always bind scope to every assignment |
| Reviewing only admin roles | Misses sensitive actions like export/approve | Categorize by action and risk |
| Letting reviewers self-certify their own special access | Conflict of interest | Enforce SoD and independent approvers when needed |
| Relying solely on last login | Accidentally revokes legitimate seasonal access | Combine business evidence, owner confirmation, and risk |
| Leaving ownerless bindings open indefinitely | Privilege creep | Deadlines, escalation, and risk-based interim actions |
| Deleting roles in an app-local copy | IdP sync re-provisions them | Revoke at the authoritative source |
| Marking complete as soon as revoke request is sent | Access remains active | Verify at source, caches, and enforcement points |
| Editing role definitions without checking holders | Unintended bulk privilege expansion | Analyze `DENY → PERMIT` diffs and review impact |
| Assuming a successful review protects objects | BOLA/IDOR persists in APIs | PEP always verifies subject/action/resource/context |

## 18. Practical Exercise: Pre-Audit Role Review

An expense management application has these roles:

```text
expense_viewer:
  expense:read

expense_creator:
  expense:read, expense:create, expense:update-own-draft

finance_approver:
  expense:read, expense:approve

finance_admin:
  expense:read, expense:approve, expense:export, user:grant-role
```

Bindings in the snapshot:

| Subject | Role/Scope | Job Context |
| --- | --- | --- |
| Lan | `finance_approver@T1` | Currently approves T1 expenses |
| Minh | `finance_admin@T1` | Transferred to reporting team |
| Hà | `expense_creator@T1`, `finance_approver@T1` | Creates and approves expenses |
| Phúc | `finance_admin@T2` | T2 technical admin with temporary approval |
| `svc-export` | `finance_admin@T1` | Only needs month-end report export |

**Tasks:**

1. Identify sensitive permissions and which role risks holding excessive privileges.
2. Name at least three findings requiring reviewer confirmation; do not assume a user already lost access based solely on job description.
3. Identify the action pair with an SoD conflict and propose how to prevent an expense creator from approving their own expense.
4. Design a dedicated least-privilege role for `svc-export`, including scope/TTL/owner.
5. Write a review record for Minh's binding with role revision, reviewer, decision, reason, and remediation status.
6. Design revocation steps for IdP or application sources, plus post-revocation API verification.
7. List at least eight tests: T1 reviewer viewing T2 bindings, sensitive role edits, stale cache, binding revision mismatch, residual ACL access, role hierarchy, missing owner, and export job.

**Self-check hints:** `finance_admin` holds `user:grant-role`, so it must not be the default privilege for a report-exporting job. Hà holds two roles with SoD risk, yet blocking self-approval also requires a **resource-level condition** (`expense.createdBy != subject.id`). Minh's new responsibilities must be verified before deciding to downgrade. Phúc in `T2` must never use admin access in `T1`. Reviews must conclude with **verified effective privileges**, not merely an on-screen approval checkmark.

## 19. Role Reviewer Checklist

- [ ] Every role has a clear business purpose, owner, scope, and version.
- [ ] Direct **and inherited** permissions are reconciled against actual need.
- [ ] Bindings from direct grants, groups/IdP, service accounts, and delegations have clear provenance.
- [ ] Reviewers are scoped to the right tenant and cannot self-certify sensitive privileges violating SoD.
- [ ] Sensitive roles, global roles, and export/approve/manage-policy permissions are assessed by risk.
- [ ] SoD conflicts and access to other users' resources are evaluated properly.
- [ ] Snapshots and revisions reflect the exact permission set inspected by the reviewer.
- [ ] Every binding receives a documented **retain/revoke/modify/investigate** decision with evidence.
- [ ] Revocation decisions are executed at the **authoritative source**.
- [ ] Effective permissions post-change, tokens/caches, and API/job paths are verified.
- [ ] Ownerless accounts, overdue reviews, and failed remediations trigger escalation.
- [ ] Audits separate review decisions, entitlement changes, and execution outcomes.
- [ ] Tenant, object, field, and context checks remain enforced on the server.

## 20. Key Takeaways

**Role review examines both defined roles and role assignments to confirm they remain necessary and properly scoped.** Good reviews start from business duties, compare effective privileges against least privilege, inspect inheritance and separation of duties, establish accountable owners/reviewers, preserve approval evidence, and **verify that downgrades or revocations actually took effect**. In multi-tenant systems, reviews must respect tenant boundaries without replacing per-request authorization: the PEP must still evaluate **subject – action – resource – context** server-side and execute only upon a valid final `PERMIT`.
