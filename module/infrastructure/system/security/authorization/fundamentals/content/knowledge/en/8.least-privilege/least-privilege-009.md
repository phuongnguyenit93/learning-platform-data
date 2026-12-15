# Reviewing privilege creep — Auditing accumulated permissions beyond current need

## Learning objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, the principle of **least privilege** requires each subject to hold only the permissions needed to perform their duties, on the right resources, within the right scope and duration. **Reviewing privilege creep**, in the **Least privilege** chapter, focuses on detecting and remediating **permissions accumulated over time**, even when each individual grant was legitimate at the time it was issued.

After this lesson, learners will be able to:

1. Explain privilege creep and distinguish it from privilege escalation or initial over-provisioning.
2. Audit effective permissions across **RBAC**, nested groups, direct ACLs, ABAC, object-level grants, tenants, service principals, and delegation.
3. Build a review inventory with grant source, business owner, justification, scope, expiration, usage evidence, and risk tier.
4. Choose among keeping, reducing, converting to time-bound access, or revoking permissions, and verify actual enforcement through the server.
5. Design access certification workflows, auditing, and tests that catch BOLA/IDOR, cross-tenant access, stale permissions via tokens/caches, and indirect grant paths.

## 1. What is privilege creep?

**Privilege creep** is the condition where a principal's permission set grows over time or fails to shrink when job needs change. As a result, the subject retains the ability to perform actions unnecessary for their current duties.

Example: Lan initially only needed to read reports in tenant A. When joining a new project, Lan received data export and document editing permissions. After transferring departments, those old permissions were never revoked. Six months later, Lan was added to another project's admin group. Each grant may have been approved at the time, yet **the current permission set** is far broader than needed.

| Phenomenon | Meaning | Example |
|---|---|---|
| **Legitimately granted permission** | Needed for a specific purpose when granted | Exporting reports for an approved project |
| **Privilege creep** | Permissions persist after duties change or grow without review | Project ended, yet export permission remains |
| **Privilege escalation** | Obtaining higher rights outside authorized workflows | Forging a role or exploiting an AuthZ bug to become admin |
| **Excessive permission** | Permissions broader than the task, possibly from initial grant | Read-only worker granted delete permission on all records |
| **Standing privilege** | Permanently active privilege even when needed only briefly | Production deploy rights active 24/7 |

Privilege creep can arise without any attacker. However, it greatly expands the blast radius if a user, service principal, token, or workload is compromised.

## 2. Why is accumulated privilege hard to spot?

Permissions do not live in a single role column. A principal can receive permissions directly and through multiple layers of relationships.

~~~mermaid
flowchart TD
    U["User: usr-42"] --> G["Group: engineering"]
    U --> R["Direct role: project-editor"]
    U --> A["Object ACL: doc-84"]
    U --> T["Membership tenant-a"]
    G --> N["Nested group: platform-admin"]
    N --> P1["Permission: deployment.write"]
    R --> P2["Permission: document.update"]
    A --> P3["Permission: document.read"]
    T --> P4["Role tenant-viewer"]
~~~

| Source | Example | Signal requiring review |
|---|---|---|
| Job role change | Employee moves teams while keeping old roles | Role no longer matches current duties |
| Multiple tenants | User moves from tenant A to B while remaining admin in A | Administrative privileges in a former organization |
| Nested groups | Engineering group added to platform-admin group | Effective permissions expand without direct membership changes |
| Object-level ACLs | Document shared with a user and never revoked | Stale grant without expiration or owner |
| Role/policy edits | Delete permission added to the `editor` role | Every member of the role inherits the new permission |
| Emergency access | Production rights granted for an incident and left active | Temporary grant turned into standing access |
| Shared service principals | New worker reuses a full-privilege service account | Workload needs are not isolated |
| Tokens/delegation | App retains scopes after integration ends | Old delegation remains valid |
| Resource hierarchy | Folder moved under a parent with broad inherited rights | Effective access expands without adding direct ACLs |

Consequently, simply listing accounts with the **admin** role misses direct grants, inherited access, object-level grants, and machine identities.

## 3. Assigned grants, effective permissions, and observed usage

Three concepts must be distinguished:

- **Assigned grants:** configured roles, groups, ACLs, scopes, and relationships.
- **Effective permissions:** actions that can actually be permitted after evaluating tenant boundaries, role/group inheritance, resources, ABAC, and policy conditions.
- **Observed usage:** actions with recorded usage traces over a period of time.

~~~text
Assigned grants + role/group inheritance + object relations
       + policy + tenant + context
            -> Effective permissions
                 -> Observed usage (when requests and telemetry exist)
~~~

**Assigned grants do not always equal effective permissions.** A document read grant may be denied by an ABAC policy when data is classified as sensitive. A role in tenant A does not apply in tenant B. **Deny-overrides** policies, when defined, can render a direct ALLOW ineffective.

**Recently unused permissions are not always unnecessary.** Incident-recovery permissions may be needed yet rarely used. Conversely, broad permissions with frequent usage traces may still need scope reduction or conversion to just-in-time access.

When evaluating a permission, clarify: who is the **principal**, which **action** is allowed, which **resource** and tenant are affected, what **context** applies, who is accountable, and whether the business need still exists.

~~~text
authorize(principal, action, resource, context) -> ALLOW | DENY

No valid ALLOW evidence -> DENY
Insufficient trusted attributes to evaluate -> fail closed
~~~

Never compute effective permissions by unioning all permissions and assuming ALLOW; you must still evaluate explicit denies, combining rules, ABAC conditions, and tenant boundaries.

## 4. Preparing data for a review cycle

Choose the review scope: a system, tenant, principal type, sensitive action, or resource set. For example: all **invoice.export** grants in tenant **north**, all production service principals, or admin grants issued during an emergency response.

| Data field | Example | Purpose |
|---|---|---|
| principalId, principalType | usr-42, human | Identify user/service/workload |
| sourceType, sourceId | group, grp-finance | Know where access originates to fix the right source |
| tenantId, resourceScope | north, project-72/* | Identify scope |
| action | invoice.export | Identify actual operation |
| effect, conditions | ALLOW, requires MFA | Understand validity conditions |
| grantedAt, expiresAt | Grant and expiration timestamps | Distinguish temporary or expired grants |
| grantedBy, approver | Grantor and approver | Trace accountability |
| businessOwner, justification | Business owner and reason | Assess current need |
| lastUsedAt, usageCoverage | Last used time, log completeness | Usage signal and confidence level |
| policyVersion | policy-v18 | Know which policy version was reviewed |
| riskTier | high | Prioritize review of sensitive permissions |

Missing fields should be marked **needs verification**; never invent a business justification for a grant just to make an inventory look complete.

### 4.1. Collect every grant path

An inventory should inspect:

1. Direct roles, permissions derived from roles, and any changes made to role permissions.
2. Nested groups, roles assigned to groups, and inheritance relationships.
3. Direct ACLs, resource shares, permissions from resource hierarchies, or ownership relationships.
4. Per-tenant memberships and administrative privileges in former tenants.
5. Service principals, API credentials, OAuth scopes, delegated grants, and time-bound emergency rights.
6. ABAC conditions, account status, resource classification, and relevant DENY rules.
7. Usage traces and events such as team transfers, project completions, owner changes, or workload shutdowns.

If a permission comes through **user → group → role → permission**, the review record should preserve that **source chain**. Deleting a direct ACL will not revoke access if a group still grants the same permission.

### 4.2. Telemetry quality

Not seeing an action in logs **does not prove the action never occurred**. Events might originate from GraphQL, batch APIs, object storage, signed URLs, job queues, or services acting on behalf of users. Record telemetry completeness as **complete**, **partial**, or **unknown**.

A **90-day** window is convenient for illustrating stale-permission detection, not a mandatory threshold. Choose review intervals based on risk, business cycles, and the purpose of the permission.

## 5. Example of cross-tenant accumulated privilege

Minh (usr-42) previously handled finance in tenant **north**, then transferred to content management in **south**.

| Source | Scope | Action | Initial assessment |
|---|---|---|---|
| Role invoice_viewer | north | invoice.read | Likely no longer needed |
| Group finance-export | north | invoice.export | Sensitive permission requiring verification |
| Direct ACL on invoice-501 | north / invoice-501 | invoice.update | Leftover from a past incident |
| Role content_editor | south | document.update | Likely current need |
| Another user's tenant_admin role | north | tenant.admin | Out of scope for Minh's review |

Removing only `invoice_viewer` may leave Minh able to export via the group and update via the direct ACL. Checking only roles in `south` misses all remaining access in `north`.

A review report must show **the actual tenant of each resource** and Minh's active membership in that tenant. **Being an editor in south does not validate admin rights in north.**

## 6. Review and privilege-narrowing workflow

~~~mermaid
flowchart TD
    A["Select review scope"] --> B["Aggregate grants and sources"]
    B --> C["Compute effective permissions and assign risk tier"]
    C --> D["Send to business owner / reviewer"]
    D --> E{"Is permission still needed?"}
    E -->|"Right scope"| F["Keep and re-confirm expiration"]
    E -->|"Too broad"| G["Reduce action / resource / tenant"]
    E -->|"Needed only temporarily"| H["Time-bound / JIT"]
    E -->|"No longer needed"| I["Revoke at exact grant source"]
    E -->|"Missing data"| J["Investigate and handle per risk tier"]
    G --> K["Verify via PDP/PEP"]
    H --> K
    I --> K
    F --> L["Record audit and next review schedule"]
    J --> L
    K --> L
~~~

### Step 1 — Capture a trustworthy snapshot

Record the extraction timestamp, role/policy versions, ACLs, and memberships. Permissions can change during a review, so before applying decisions, compare versions or re-query live permissions. Never revoke based on a stale table while overriding newly approved grants.

### Step 2 — Prioritize by risk

Prioritize high-impact grants: **tenant.admin**, **identity.manage**, **policy.update**, **invoice.export**, **secret.read**, **production.deploy**, **resource.delete**, and sensitive data reads.

Do not assume every read permission is low risk. Reading personal data, financial reports, or secrets can be far more sensitive than modifying a test resource.

### Step 3 — Choose authorized reviewers

Reviewers may be business owners, system managers, or resource owners, alongside security oversight. Do not allow the holder of a sensitive privilege to be the **sole self-certifier** deciding whether they keep it.

The review system itself must enforce server-side authorization: viewing grants, certifying access, editing policies, and revoking permissions are distinct actions. Do not grant read access to sensitive document contents merely so a reviewer can inspect authorization metadata.

### Step 4 — Record specific decisions

| Decision | When appropriate | Action |
|---|---|---|
| **Keep** | Current need is evidenced and scope fits | Record owner, justification, approver, next review date |
| **Reduce** | Permission still needed, but scope is too broad | Narrow action, resource, tenant, or quota |
| **Time-bound / JIT** | Needed only for a specific window or event | Grant temporarily with approval and auto-expiration |
| **Revoke** | Duty ended or no basis to keep | Revoke at exact grant source; verify access loss |
| **Investigate** | Missing owner, evidence, or unclear impact | Escalate; if high-risk, restrict temporarily per policy |

Never turn "reviewer did not respond" into **keep forever by default**. Define overdue escalation rules based on risk and business impact. Essential operational privileges may require putting a replacement in place before revocation.

### Step 5 — Controlled remediation

A principal may receive the same permission from multiple paths. Verify **effective permissions after the change**, not merely the presence or absence of one grant row.

For shared roles or groups, avoid modifying global permissions without knowing how many principals are affected. You can create a narrower role and migrate individual workloads/users onto it—preserving legitimate duties while eliminating excess access.

### Step 6 — Verify, audit, and close the review cycle

After revoking or reducing access, test against the PDP or real API with the same **principal, action, resource, tenant, and context**. Confirm the action is no longer ALLOWed while necessary actions still work.

Never treat marking a grant inactive in the DB as proof of completion: tokens, caches, group-inherited rights, sessions, and queued jobs may remain active. A review finishes only when **effective permissions** are verified against policy.

## 7. PostgreSQL example: finding candidate grants for review

Suppose `authorization_grants` has `id`, `principal_id`, `tenant_id`, `action`, `resource_scope`, `source_type`, `created_at`, `expires_at`, and `active`; `grant_usage` has `grant_id` and `last_used_at` (recorded by the enforcement path).

The PostgreSQL query below fetches **candidates** that have expired or show no recent usage trace:

~~~sql
-- The 90-day threshold is illustrative only; do not auto-revoke.
WITH review_candidates AS (
    SELECT
        g.id AS grant_id,
        g.principal_id,
        g.tenant_id,
        g.action,
        g.resource_scope,
        g.source_type,
        g.created_at,
        g.expires_at,
        u.last_used_at,
        CASE
            WHEN g.expires_at IS NOT NULL
                 AND g.expires_at <= CURRENT_TIMESTAMP
                THEN 'expired_but_active'
            WHEN u.last_used_at IS NULL
                 AND g.created_at < CURRENT_TIMESTAMP - INTERVAL '90 days'
                THEN 'no_observed_usage'
            WHEN u.last_used_at < CURRENT_TIMESTAMP - INTERVAL '90 days'
                THEN 'stale_observed_usage'
            ELSE 'other'
        END AS review_reason
    FROM authorization_grants AS g
    LEFT JOIN grant_usage AS u ON u.grant_id = g.id
    WHERE g.active = TRUE
)
SELECT
    grant_id, principal_id, tenant_id,
    action, resource_scope, source_type,
    created_at, expires_at, last_used_at, review_reason
FROM review_candidates
WHERE review_reason <> 'other'
ORDER BY
    CASE WHEN review_reason = 'expired_but_active' THEN 0 ELSE 1 END,
    tenant_id, principal_id, grant_id;
~~~

**Limitations:** This query inspects only direct grants in the illustrative table. It does not detect permissions from nested groups, role hierarchies, inherited ACLs, tenant memberships, ABAC policies, or OAuth scopes stored elsewhere. Merge all sources to build an accurate effective-permission view.

**An empty `last_used_at` does not prove a permission was never used.** Telemetry may be incomplete. Likewise, an expired grant still marked active in the database is not necessarily effective: the PDP may already block it by `expires_at`; verify through the server.

## 8. TypeScript example: generating candidates without auto-revoking

Suppose `baseline` is the set of actions confirmed by the business owner as matching current duties in each tenant. The function below only produces **review findings**, without modifying permissions automatically.

~~~typescript
type Action =
  | "invoice.read"
  | "invoice.export"
  | "invoice.delete"
  | "document.update"
  | "tenant.admin";

type Grant = {
  id: string;
  principalId: string;
  tenantId: string;
  action: Action;
  source: "direct" | "role" | "group" | "object_acl" | "service";
  resourceScope: string;
  expiresAt: Date | null;
  lastUsedAt: Date | null;
  usageCoverage: "complete" | "partial" | "unknown";
  justification: string | null;
};

type ReviewedBaseline = {
  principalId: string;
  allowedActionsByTenant: ReadonlyMap<string, ReadonlySet<Action>>;
};

type ReviewFinding = {
  grantId: string;
  reasons: string[];
  recommendation: "review";
};

function findReviewCandidates(
  grants: readonly Grant[],
  baseline: ReviewedBaseline,
  now: Date,
  staleAfterDays: number
): ReviewFinding[] {
  const threshold = now.getTime() - staleAfterDays * 24 * 60 * 60 * 1000;
  const findings: ReviewFinding[] = [];

  for (const grant of grants) {
    if (grant.principalId !== baseline.principalId) continue;
    const reasons: string[] = [];

    const expected = baseline.allowedActionsByTenant.get(grant.tenantId);
    if (!expected || !expected.has(grant.action)) {
      reasons.push("outside_current_baseline");
    }

    if (grant.expiresAt && grant.expiresAt.getTime() <= now.getTime()) {
      reasons.push("expired_grant");
    }

    if (!grant.justification?.trim()) {
      reasons.push("missing_justification");
    }

    if (
      grant.usageCoverage === "complete" &&
      grant.lastUsedAt &&
      grant.lastUsedAt.getTime() < threshold
    ) {
      reasons.push("stale_observed_usage");
    }

    if (grant.usageCoverage !== "complete") {
      reasons.push("usage_evidence_incomplete");
    }

    if (reasons.length > 0) {
      findings.push({
        grantId: grant.id,
        reasons,
        recommendation: "review"
      });
    }
  }
  return findings;
}
~~~

Usage example:

~~~typescript
const baseline: ReviewedBaseline = {
  principalId: "usr-42",
  allowedActionsByTenant: new Map([
    ["south", new Set<Action>(["document.update"])]
  ])
};

const findings = findReviewCandidates(
  grants, baseline, new Date(), 90
);

// findings require owner confirmation before remediation.
// DO NOT automatically set grants inactive at this step.
~~~

This illustrative code does not evaluate full effective permissions: it omits DENY rules, ABAC, role hierarchies, nested groups, object-level grants, and contextual conditions. An action/tenant baseline alone does not capture fine-grained resource scopes. In production, reconcile findings against the authoritative policy engine and entitlement graph.

## 9. Reviewing service principals, JIT, and emergency permissions

### 9.1. Service permissions

Service principals often hold broad privileges while receiving little visibility. Reviews should ask:

- Which workload uses this identity? Are its owner and production/staging environment clear?
- Which exact actions, tenants, and resources does the service actually need?
- Is one administrative account shared across multiple jobs?
- Are there long-lived credentials, ownerless API keys, or unused OAuth scopes?
- Are there delegated tasks acting on behalf of users? Are service actor, effective principal, and delegated scope still accurate?
- When roles change or grants are revoked, how long do the workload's tokens or caches stay valid?

For example, **report-exporter** only needs `report.read` in tenant A, yet holds `report.delete` and `tenant.admin` via a shared role. Move the service to the smallest role needed for its job, then verify that report-reading jobs still succeed and report deletion is DENYed.

### 9.2. Just-in-time and time-bound access

**JIT (just-in-time)** activates permissions when needed, after approval and for a bounded duration. For example, an operator receives `production.deploy` only during a release window. Expiration must be enforced by the PDP/PEP and appropriate token/cache rules—never merely displayed as "expired" in the UI.

### 9.3. Break-glass

**Break-glass** is an emergency privilege mechanism with explicit activation conditions, scope, time limit, MFA or equivalent controls, full logging, and post-incident review.

Rarely used break-glass access is not automatically privilege creep. Evaluate **contingency need, privilege scope, ownership, activation mechanism, and revocation** so emergency rights never turn into a standing admin role.

## 10. Revocation must propagate across enforcement layers

~~~mermaid
flowchart LR
    A["Revocation approved"] --> B["Remove exact grant/group/role"]
    B --> C["Sync policies and memberships"]
    C --> D["Invalidate decision caches"]
    D --> E["Handle active tokens/sessions/jobs"]
    E --> F["Verify via PEP/PDP and audit"]
~~~

| Layer | Risk if skipped | Mitigation |
|---|---|---|
| Role/group/ACL | Another grant path still ALLOWs | Recompute all grant paths and effective permissions |
| PDP/cache | Stale ALLOW decision is reused | Full cache key (principal/action/resource/tenant/policy), invalidation/TTL |
| JWT/session | Old roles or scopes persist until token expiry | Short TTL, refresh/revocation, live grant checks when needed |
| Service credential | Old workload still authenticates | Revoke credential/grant by owner, rotate when needed |
| Async tasks | Queued jobs continue using old permissions | Re-check permissions or use time-limited delegation at execution time |
| Secondary APIs | Main route blocked while download, batch, or signed URLs still work | Test every data access path |

When revocation happens concurrently with a write request, define when revocation takes effect and handle **TOCTOU** using appropriate transactions, locks, or versioning. When the PDP/PIP cannot resolve permissions, apply **fail closed** for protected operations.

## 11. SoD: combinations of permissions also require review

**Separation of Duties (SoD)** separates conflicting responsibilities. Individual permissions may each be valid, yet combining them introduces new risk.

| Combination | Risk |
|---|---|
| `vendor.create` + `payment.approve` | One person can create a vendor and approve payments to it |
| `invoice.edit` + `invoice.approve` | One person can edit and approve the same invoice |
| `policy.edit` + `policy.publish` | Lacks independent review before publishing policies |
| `user.grant_admin` + `self-approve` | User can expand their own privileges |

There is no single universal ban for every system. Some policies allow one person to hold both permissions, provided they **cannot perform both actions on the same resource**. That is an RBAC/ABAC and context condition enforced on the server.

Privilege creep reviews should detect **newly formed permission combinations** caused by group additions, role assignments, policy changes, or duty transfers—even when no single grant looks unusual on its own.

## 12. Auditing, metrics, and review cadence

A review outcome must answer **who holds access, which permission, what scope, which source, who reviewed it, what decision was made, and whether post-remediation verification succeeded**.

~~~json
{
  "reviewId": "review-2026-q4-017",
  "grantId": "grant-884",
  "principalId": "usr-42",
  "tenantId": "north",
  "action": "invoice.export",
  "source": "group:finance-export",
  "decision": "revoke",
  "reason": "assignment_ended",
  "reviewerId": "usr-70",
  "policyVersion": "v18",
  "remediationStatus": "verified",
  "verifiedDecision": "DENY"
}
~~~

This is illustrative data. Real records also need timestamps, owners, evidence references, remediation method, and worker actor identity if automated execution applies changes. Never log tokens, private keys, passwords, or sensitive contents. The review system itself requires access control because it exposes privilege structures.

| Metric | Meaning | Limitation |
|---|---|---|
| Review coverage | Share of in-scope grants/principals with decisions | Does not reflect review quality |
| Overdue reviews | Items past control schedule | Break down by risk tier |
| Excess grants confirmed | Grants confirmed unnecessary | Depends on inventory accuracy |
| Remediation completion | Share of reductions/revocations applied and verified | Exclude mere approval clicks |
| Time-to-revoke | Time from decision to actual loss of effective access | Tokens/caches may lag DB state |
| Temporary grant expiry success | Bounded grants actually lose access after expiry | Must test through the PEP |

Alongside fixed risk-based cycles, run event-driven reviews: team transfers, project completion, owner changes, workload decommissioning, role expansion, detection of broad sharing, or emergency privilege grants. **Review cadence must match business needs and risk**, with no single universal day count for every organization.

## 13. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking only direct roles | Misses groups, ACLs, inheritance | Trace source chains and compute effective permissions |
| Asking only the user who holds access | Easy self-certification of broad rights | Require independent reviewers (business/resource owners) |
| Keeping overdue items automatically | Privilege creep persists | Define risk-based overdue handling rules |
| Equating empty `lastUsedAt` with unused | Wrongful revocation due to missing logging | Track telemetry quality |
| Removing one grant while another path remains | Access still ALLOWed | Recompute effective permissions and verify |
| Ignoring tenant/object scope | Legacy tenant access is overlooked | Report per tenant and scope separately |
| Editing shared roles without impact checks | Users/services lose legitimate access | Assess dependencies and roll out safely |
| Updating grant status only in the DB | Tokens/caches/jobs retain privileges | Verify enforcement and handle active lifetimes |
| Checking only in the UI | APIs remain directly callable | Verify every action through the server |

## 14. Test matrix

Set up at least two principals, two tenants, roles/groups, a direct ACL, and a service principal. Verify results against the backend/PDP/PEP under real policy rules.

| Scenario | Expected outcome |
|---|---|
| User changes teams while old role stays active | Flagged as review candidate outside baseline |
| User holds access in both tenant A and B | Report separates the two tenant scopes |
| Direct role removed while permission remains via group | Revocation not treated as complete; remaining path detected |
| User retains an ACL to read one invoice | Object-level ACL appears in the review |
| Delete permission added to `editor` role | Review detects increased effective permissions for members |
| Staging service holds production grant | Flagged as anomalous scope and real access tested |
| Rarely used grant with incomplete logs | Marked unknown/investigate rather than auto-removed |
| Temporary grant expired while old token remains valid | Action verified against revocation policy, not just DB state |
| Worker acts on user's behalf with stale delegated scope | Checks service, user, scope, and tenant |
| File remains downloadable via secondary URL after revocation | Bypass path detected; review stays open |
| User lacking `access.review` calls approve API | Server must DENY |
| Role changes while reviewer is approving | Version change detected and re-evaluated |
| Narrowed from `invoice.export` to `invoice.read` | Valid read stays ALLOW; export must DENY |

## 15. Case study exercise: the project ended, the access stayed

**Context:** A SaaS platform has tenants **atlas** and **nova**.

- An (usr-11) is currently a `viewer` in nova, and was formerly `project_admin` in atlas.
- Group `atlas-export` grants `report.export`; An remains in the group even though the project has ended.
- An still has a `document.update` ACL on `doc-atlas-90`.
- Service `sync-worker-prod` has `tenant_admin` in atlas, though it only needs to read a subset of synced documents.
- Role `project_editor` recently had `document.delete` added; members have not yet been reviewed.
- An engineer was granted `production.deploy` for an incident, with no expiration date.

**Questions:**

1. Which permissions need review? Is there enough evidence to auto-revoke all of them?
2. If only An's `project_admin` role in atlas is removed, which access paths may still remain?
3. Why must `project_editor` members be reviewed even though nobody was assigned a new role?
4. How can `sync-worker-prod`'s privileges be narrowed?
5. What model should `production.deploy` move to?
6. After revoking An's `report.export`, how do you verify the result?

**Suggested answers:**

1. The old role, export group, direct ACL, overly broad worker role, newly added delete permission, and unbounded deploy permission are all candidates. Concluding revocation requires checking owners, current duties, impact, and policies—not just last-used dates.
2. `atlas-export` group membership, the `doc-atlas-90` ACL, or other indirect grants can still yield ALLOW. All sources must be identified.
3. Changing the role's permissions increases effective permissions for all members without changing role assignments.
4. Replace `tenant_admin` with `document.read` scoped to the exact tenant and list of documents needing sync; assign an owner and appropriate lifetime; verify the job still works.
5. Use a JIT/time-bound grant with approval, auditing, and revocation after the task window; break-glass follows its own workflow.
6. Remove the grant at the exact source, handle caches/tokens/sessions/jobs per policy, call the export endpoint through the PEP as An for the target tenant/resource to confirm DENY, and confirm no alternate grant path remains.

## Key takeaways

**Reviewing privilege creep means comparing current effective permissions against current duties, tracing every grant source, and verifying reductions or revocations.** Reviews must examine **principal, action, resource, context**, RBAC/ABAC, object-level grants, tenants, service principals, and delegation scopes. Low usage is a **signal**; decisions to keep or revoke require evidence, ownership, and clear scope. After changes, test on the server and account for active tokens, caches, and running jobs. Remediation is complete only when effective permissions match the target policy.
