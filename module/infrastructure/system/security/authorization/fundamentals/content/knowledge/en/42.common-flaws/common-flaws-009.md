# Privilege Creep: Accumulating Access Privileges Beyond Need Over Time

## Lesson Objectives

Within the **Common flaws** chapter of module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, this lesson explains **privilege creep**: access rights of a user, group, or workload gradually expand or persist longer than business need because provisioning happens faster than review and revocation. This topic connects directly to authorization by **subject, action, resource, and context**, RBAC, ABAC, object-level rights, tenants, server-side controls, policy management, auditing, and testing access control flaws.

After completing this lesson, you will be able to:

- Distinguish **privilege creep**, **privilege escalation**, and broad-but-approved access.
- Identify overlapping permission paths: roles, groups, direct grants, object ACLs, tenants, delegations, service accounts, and emergency access.
- Analyze the **joiner–mover–leaver** lifecycle, duty changes, tenant transfers, and where residual privileges arise.
- Design **least privilege** controls, grant expirations, reviews, separation of duties, and auditable revocations.
- Write checks detecting expired grants, stale rights, indirect privileges, and cached authorization decisions that remain effective.
- Test both **grant management paths** and **runtime authorization decisions** across APIs, repositories, jobs, and tenants.

## 1. What is privilege creep?

Suppose Alice joins the accounting department of tenant A and receives role `billing-viewer`. Three months later she takes on auditing duties and gets `billing-auditor`. Later Alice transfers to support, receiving `support-agent`, yet her accounting roles remain attached. During an incident, she also receives an indefinite `invoice:export` grant.

Each individual grant made sense **at that moment**, yet after several changes Alice accumulates far more privileges than her current role requires. Consequently:

- If Alice's account is compromised, the attacker gains a much larger blast radius than necessary.
- Alice can accidentally or intentionally use an old privilege to read/export sensitive data.
- Updating one role might not remove equivalent access because **another grant** still provides it.
- Security teams struggle to explain **why a privilege exists**, who approved it, and when it should end.

**Privilege creep is the accumulation or retention of privileges no longer aligned with approved current needs.** It is a **privilege lifecycle** risk, not necessarily triggered by a technical exploit at first. If a user later abuses accumulated rights against business intent, it becomes misuse of authority; if the system permits exceeding authorization boundaries, it can also become privilege escalation.

### Distinguishing related concepts

| Concept | Essence | Example |
| --- | --- | --- |
| **Privilege creep** | Accumulating or retaining privileges beyond current need | Employee transferred teams yet retains admin role on old project |
| **Vertical privilege escalation** | Crossing privilege tiers | Viewer exploits API to grant self `tenant-admin` |
| **Horizontal privilege escalation** | Crossing peer user, object, or tenant boundaries | User A reads User B's private data |
| **Excessive permission at grant time** | Granting broader rights than needed from day one | Creating a read-only service account with `*:*` |
| **Authorized privileged access** | Elevated rights with explicit approval, scope, purpose, and expiry | Admin granted 30-minute incident-response access |

A broad role is not automatically privilege creep if the holder genuinely needs it and controls apply. Conversely, even a narrow permission like `invoice:read` becomes serious residual creep if granted across **all customer tenants** after the user leaves the team.

## 2. Effective privileges combine multiple sources

Detecting privilege creep requires looking beyond a `user_roles` table. In modern applications, permissions originate from:

| Permission Source | Example | Accumulation Risk |
| --- | --- | --- |
| **RBAC roles** | `billing-admin` in tenant A | New roles added without removing old roles |
| **Role hierarchy** | `tenant-admin` includes `billing:write` | Indirect permissions overlooked during reviews |
| **Groups / IdP sync** | Group `finance-legacy` grants multiple roles | Transferred departments while remaining in old group |
| **Direct grants** | `invoice:export` granted directly to Alice | Exceptions lacking expiration or owner |
| **Object ACL / ownership** | Alice shared on document `DOC-9` | Access never revoked after project ends |
| **Tenant / project membership** | Read access to tenant B from legacy support contract | Residual cross-tenant rights |
| **Delegation / impersonation** | Authority to act on behalf of another user | Delegation sessions or approvals lasting too long |
| **Service / workload identity** | `report-worker` can access all invoices | Workload shifts duties without scope reduction |
| **Break-glass / emergency access** | Emergency support access | Temporary access accidentally becomes permanent |
| **Tokens / sessions / caches** | JWT holds old roles, cache holds stale `ALLOW` | Privileges remain **temporarily active** post-revocation |

Effective permissions depend on the system's rule-combining model. A simple conceptual model:

```text
candidate_grants(subject, scope)
    = direct_grants
    + role_grants
    + inherited_group_grants
    + object_ACL_grants
    + valid_delegations

decision = policy_engine(
    subject,
    action,
    resource,
    trusted_context,
    candidate_grants,
    explicit_denies_and_constraints
)
```

This is **not** unconditional permission addition: policies may contain explicit `DENY`s, separation of duties, tenant isolation, membership status, data labels, time windows, or other ABAC rules. Evaluate **effective permissions in real context**, rather than merely counting roles.

### Provenance questions to answer

For every permission a subject can actually exercise, the system should be able to explain:

1. **Grant source:** direct role, group, ACL, delegation, or service credential?
2. **Scope:** which tenant, project, object, action, and data fields?
3. **Business justification:** which duty or approved ticket required the access?
4. **Accountability:** who requested it, who approved it, who owns the resource?
5. **Lifecycle:** when did it start, when does it expire, when was it last used or reviewed?
6. **Conditions:** approval, device posture, shift/time window, deny rules, or step-up auth?

A report stating `Alice: 7 roles` is inconclusive. Conversely, a single `tenant:*:export` grant can pose massive risk without clear need and tight bounds.

## 3. Threat model: how privilege creep forms

### 3.1. Typical accumulation path

```mermaid
flowchart TD
    A[Employee joins Finance group] --> B[Assigned billing-viewer role]
    B --> C[Transfers to Support]
    C --> D[Added support-agent role]
    C --> E[Finance role not removed]
    D --> F[Added export grant for incident handling]
    E --> G[Effective permission set expands]
    F --> G
    G --> H{Expiration / review controls active?}
    H -- Yes --> I[Revoke unneeded grants]
    H -- No --> J[Privilege creep persists]
    J --> K[Expanded blast radius if account is abused]
```

Weaknesses do not live solely in role-assignment APIs. They stem from **HR/staffing change workflows**, incomplete group syncs, unowned roles, forgotten direct object ACLs, fragmented tenant metadata, or non-expiring temporary grants.

### 3.2. Assets and trust boundaries

For the authorization module, protected assets include tenant data, sensitive invoices, user accounts, role assignments, policies, audit logs, tokens/sessions, and service credentials.

Key boundaries:

- **User/UI → API:** users can supply `roleId`, `tenantId`, and `expiresAt` in requests. Those values never prove authority to claim access.
- **Provisioning/IAM → Services:** grant/revoke decisions must originate from an authoritative source; individual services must not keep indefinite permission copies.
- **Human user → workload rights:** a user enqueueing a job does not turn the job into a principal holding all user or admin rights.
- **Tenant A → Tenant B:** roles in A never transfer to B; cross-tenant support operations require explicit policy.
- **Policy decision → caches/sessions:** a committed revocation does not instantly strip privileges from caches, JWTs, or open connections without propagation/re-checks.

### 3.3. Abuse scenario and impact

A support account retains `invoice:export` from an old project. An attacker hijacks a valid session of that account. Because the export API still honors the broad grant, the attacker can export customer data the account no longer needs. This is the consequence of **unrevoked privileges**; since the request falls under active technical permissions, enforcement returns `ALLOW` even though access is **no longer business-approved**.

Defense therefore requires two layers:

1. **Privilege lifecycle processes** so unjustified grants are detected and revoked.
2. **Server-side policy enforcement** so permissions cannot be applied to the wrong tenant, resource, action, or context.

## 4. Joiner–mover–leaver: three moments prone to creep

| Event | Common Flaw | Appropriate Control |
| --- | --- | --- |
| **Joiner** | Assigning overly broad default roles or cloning another employee's rights | Minimal role per job duty, approval, and concrete scope |
| **Mover** (team/role/project change) | Adding new rights without reconciling old rights | Compare before/after privileges, revoke unneeded grants |
| **Leaver** | Disabling primary account while forgetting sessions, groups, service tokens, shared ACLs | Offboard across IAM, tenants, ACLs, credentials; audit outcome |
| **Temporary rights** (support, on-call) | Emergency grants without expiration | Mandatory TTL, just-in-time access, post-incident review |
| **Tenant transfer** | Legacy tenant memberships/roles stay active | Reconcile per-tenant scope and cross-tenant rights |
| **Resource changes** | Project changes owner while old ACLs persist | Object ACL lifecycle, owner/authorization revision checks |

For example, Alice moves from Finance to Support. A safe transition asks not "add `support-agent`", but **"what should effective privileges be after the move?"**. Post-transfer, reconcile current rights against the approved **target baseline** for the new role; exceptions require justification, scope, and dedicated expiration.

### Caution with legitimate shared access

Never blindly wipe all historical ACLs whenever a user switches departments. Alice may retain approved cross-functional responsibilities. Instead, generate a **candidate review list** with owners and evidence rather than assuming every privilege outside the new department is invalid.

## 5. RBAC, ABAC, and tenants in controlling privilege creep

### 5.1. RBAC: task-aligned roles, never endless accumulation

Define roles by **duty** and **scope**, avoiding a catch-all "super-user" role. Maintain a role catalog with owners, permission descriptions, grant rules, and versions. When duties change:

- Identify roles granted directly and indirectly through groups.
- Compare against the new position's baseline and approved exceptions.
- Remove unneeded assignments without deleting role definitions used by others.
- Check whether **another role** grants the same permission.

**Separation of duties (SoD):** certain roles must not coexist, such as payment creator and payment approver. Policies can check SoD at both role-grant time and action-execution time—not merely in the UI.

### 5.2. ABAC: scopes and conditions instead of permanent grants

ABAC can bound privileges by:

- **Task/purpose:** permit tenant B support only against an approved ticket.
- **Time:** export permission expires when the support shift ends.
- **Resource:** grant applies only to project P1 documents or non-sensitive labels.
- **Relationship:** user may read only owned or explicitly shared objects.
- **Status:** active membership, valid approval, compliant device posture.

ABAC does not cure privilege creep if conditions are overly loose or ticket attributes go stale. A timeless grant tagged `purpose=support` where clients self-assert purpose remains easily abused.

### 5.3. Object-level and tenant-level permissions

Role `project-editor` in `project A-P1` does not mean editing `project A-P2`. Role `tenant-admin` in tenant A does not grant management of tenant B. A review table must show at least:

```text
principal_id | permission       | tenant | resource_scope | source         | expires_at
-------------+------------------+--------+----------------+----------------+-----------
alice        | document:update  | A      | project:A-P1   | role:editor    | ongoing
alice        | invoice:export   | A      | tenant:A       | direct:ticket7 | 2026-12-01
alice        | invoice:read     | B      | project:B-P2   | acl:share83    | 2026-12-15
```

Values are illustrative. Reviewing "Alice can export" without knowing **which tenant's exports** hides overly broad scopes. Likewise, revoking a role in tenant A must not accidentally break valid roles in tenant B.

## 6. Preventing privilege accumulation at grant time

### 6.1. Least privilege and default expirations

Every privilege request should specify at minimum:

1. **Clear subject:** verified user, group, or workload.
2. **Concrete action/permission:** avoid wildcards unless necessary.
3. **Resource/scope:** permitted tenant, project, object, or fields.
4. **Justification and owner:** approved duty or ticket.
5. **Expiration or end condition:** permanent grants are deliberate decisions requiring periodic review.
6. **Independent approver** for high-risk rights, alongside SoD constraints.

For instance, "Let Alice export tenant B data to investigate" becomes "Grant `invoice:export` to Alice for tenant B, scoped to ticket T-73, expiring at end of shift, audited, and approved by tenant B's owner"—rather than an indefinite org-wide `billing-admin` role.

### 6.2. Just-in-time (JIT) and just-enough access (JEA)

**JIT:** grant privileges only when needed after verifying conditions, expiring automatically at timeout; minimizes standing privilege exposure.

**JEA:** grant exact permissions and scopes sufficient for the task instead of full admin roles. For example, grant support `invoice:read` on one ticket rather than `invoice:delete` or `users:manage`.

Temporary privileges need **expiration enforcement at the decision point**, not just an end-of-day cleanup script. If background cleanup lags while policy treats expired grants as active, privileges outlive their expiration.

### 6.3. Controlled break-glass access

Emergency privileges may be necessary, yet must require:

- Incident justification, actor, and approval/controls commensurate with risk.
- Explicit scope and tight time limit; step-up auth if policy demands.
- Auditing of actions taken and alerts to responsible owners.
- Post-incident review and **automatic revocation**; never let an "emergency role" turn permanent.

Requesters must never self-approve emergency access and erase audit records of their own activity.

## 7. Detecting privilege creep with inventories and access reviews

A practical review workflow typically includes:

```mermaid
flowchart TD
    A[Collect grants from IAM, groups, roles, ACLs, tenants] --> B[Compute effective access per policy]
    B --> C[Compare against current duties / baseline / owner]
    C --> D{Grant still needed and justified?}
    D -- Yes --> E[Confirm, record next review date]
    D -- Unclear --> F[Route to owner for review]
    D -- No --> G[Create revocation plan]
    F --> D
    G --> H[Execute revocation and invalidation]
    H --> I[Verify actual access post-revocation]
    I --> J[Audit and reconcile results]
```

### What must the inventory contain?

| Field | Purpose |
| --- | --- |
| `principal_kind / issuer / id` | Distinguish humans from services and identity sources |
| `permission / role_id / group_id` | Identify rights and inheritance paths |
| `tenant_id / resource_scope` | Identify organizational/object boundaries |
| `grant_id / source_type / source_ref` | Trace back to direct grant, group, role, or ACL |
| `granted_by / approved_by / reason_ref` | Establish accountability and justification |
| `created_at / expires_at / last_reviewed_at` | Track grant age and expiration |
| `last_observed_use_at` | Assist reviewing unused rights, never sole proof |
| `policy_version / revision` | Correlate effective decisions and changes |
| `review_owner / review_decision` | Track who confirmed retention or revocation |

**"Unused for 90 days" does not prove a grant is useless.** Some rights exist for rare incident recovery or compliance. Conversely, frequent use does not prove legitimacy either. Usage telemetry is merely **a review signal**, combined with business need, owner confirmation, and sensitivity.

### SQL query to find review candidates

This example **assumes an illustrative schema** with `access_grants` (direct grants), `tenant_memberships`, and corresponding columns. It identifies **candidates** only; it does not auto-revoke nor cover groups/ACLs/role hierarchies.

```sql
SELECT
    g.id AS grant_id,
    g.principal_id,
    g.permission,
    g.tenant_id,
    g.resource_scope,
    g.expires_at,
    m.status AS membership_status
FROM access_grants AS g
LEFT JOIN tenant_memberships AS m
    ON m.user_id = g.principal_id
   AND m.tenant_id = g.tenant_id
WHERE g.revoked_at IS NULL
  AND (
      (g.expires_at IS NOT NULL AND g.expires_at <= CURRENT_TIMESTAMP)
      OR m.user_id IS NULL
      OR m.status <> 'active'
  );
```

Findings like "unrevoked yet expired grant" or "user lacks active tenant membership" warrant **reconciliation**, though they may not be exploitable bugs if runtime policy already checks `expires_at` and blocks access. Systems also have service principals outside `tenant_memberships`—**filter by principal kind** when running real queries.

For full visibility, extend reporting across group memberships, role inheritance, object ACLs, conditional grants, and workload identities. Collapsing everything into a single `COUNT(*)` obscures **scope, sensitivity, and access conditions**.

### Access certification / recertification

Periodic access reviews should present reviewers with:

- What the user/service can actually do, on which resources/tenants.
- Which source granted it, when, and why.
- Any SoD conflicts, sensitive rights, or expired purposes.
- Reviewer options to **retain**, **reduce**, **revoke**, or **escalate for clarification**, with rationale.
- Evidence that the decision **actually executed**, not merely "owner clicked view".

Review cadences can prioritize sensitive rights and broad scopes; tenant-wide admin roles typically need tighter cycles and stricter approvals than single-document read access. Relying solely on periodic reviews while ignoring mover/leaver events leaves significant exposure windows.

## 8. Revoking the right grants and ensuring rights actually expire

"Remove Alice's export rights" is easy to get wrong:

- Removing `billing-auditor` while Alice still inherits `invoice:export` from group `finance-legacy`.
- Removing a grant in tenant A while ACLs or memberships in tenant B remain.
- Committing role revocation while JWTs carry stale claims or decision caches still return `ALLOW`.
- Terminating user sessions while an active background export job continues under separate service privileges.

Hence **revoke one grant ≠ revoke all effective permissions**. Specify concrete targets:

1. **Which assignment/grant is revoked?** Identify ID, source, and scope.
2. **Do other paths still grant the same permission?** Roles, groups, direct grants, ACLs, delegations.
3. **When must the change take effect?** Next request immediately or within a defined SLA?
4. **Which caches/sessions/tokens/workers require invalidation or re-evaluation?**
5. **How is effectiveness proven?** Audit commits, revisions, and negative post-revocation tests.

### Verifiable revocation sequence

```mermaid
sequenceDiagram
    autonumber
    actor O as Access owner
    participant IAM as IAM / Role Service
    participant DB as Grant database
    participant EV as Audit outbox
    participant PEP as API / Policy Enforcement
    O->>IAM: Request revocation of specific grant
    IAM->>IAM: Verify actor, approval, tenant, and policy
    IAM->>DB: Transaction: revoke + increment revision
    IAM->>EV: Record revocation event in same transaction
    DB-->>IAM: Commit
    IAM-->>O: Committed result
    EV-->>PEP: Revision / invalidation event
    PEP->>PEP: New request checks current authorization data
    PEP-->>O: Evidence of DENY under updated policy
```

An outbox commits the grant change and event intent atomically; it **does not guarantee** every consumer receives the event instantly. Where near-instant revocation is required, the PEP must fetch sufficiently fresh revisions/permissions or use synchronous mechanisms rather than relying solely on async queues.

### Audits must separate action from outcome

Distinguish between:

- `authorization.decision`: who was permitted to request revocation?
- `role_assignment.revoked` or `access_grant.revoked`: which grant was **actually** revoked on commit?
- `access_invalidation.requested/completed/failed`: how caches or sessions were refreshed.
- `access_review.decision`: which privileges reviewers chose to keep/remove and why.

Example audit event:

```json
{
  "event_type": "access_grant.revoked",
  "event_id": "evt-541",
  "actor": { "kind": "user", "id": "security-reviewer-1" },
  "target_principal": { "kind": "user", "id": "alice" },
  "grant_id": "grant-204",
  "permission": "invoice:export",
  "tenant_id": "tenant-a",
  "resource_scope": "tenant:tenant-a",
  "reason_code": "ACCESS_REVIEW_NOT_NEEDED",
  "review_ref": "review-q4-17",
  "policy_version": "iam-v8",
  "outcome": "COMMITTED"
}
```

Never log raw access tokens, refresh tokens, cookies, passwords, or excessive personal data. Protect audits from modification or deletion by the users being reviewed or the administrators performing grants.

## 9. Stopping privilege creep at server enforcement points

Grant hygiene never replaces **authorization checks on every access path**. Specifically, if an expired grant still exists in the DB, the server must **never treat that grant as active**.

The TypeScript example below illustrates checking invoice read permissions. `VerifiedContext` is built after authentication; `grants` are permissions resolved across roles/groups/direct grants/ACLs from an authoritative source with sufficiently fresh revision. This is **decision pseudocode**, not a complete IAM implementation.

```typescript
type VerifiedContext = {
  subjectId: string;
  tenantId: string;      // Verified membership and scope
  authenticated: boolean;
  sessionActive: boolean;
};

type Invoice = {
  id: string;
  tenantId: string;
  ownerId: string;
};

type ResolvedGrant = {
  principalId: string;
  permission: "invoice:read:any" | "invoice:read:own";
  tenantId: string;
  resourceId: string | null; // null = tenant-scoped permission
  activeFromMs: number;
  expiresAtMs: number | null;
  revokedAtMs: number | null;
};

function canReadInvoice(
  ctx: VerifiedContext,
  invoice: Invoice,
  resolvedGrants: readonly ResolvedGrant[],
  nowMs: number
): "ALLOW" | "DENY" {
  if (!ctx.authenticated || !ctx.sessionActive) return "DENY";
  if (ctx.tenantId !== invoice.tenantId) return "DENY";

  const allowed = resolvedGrants.some(g => {
    if (g.principalId !== ctx.subjectId) return false;
    if (g.tenantId !== invoice.tenantId) return false;
    if (g.resourceId !== null && g.resourceId !== invoice.id) {
      return false;
    }
    if (g.revokedAtMs !== null || g.activeFromMs > nowMs) return false;
    if (g.expiresAtMs !== null && nowMs >= g.expiresAtMs) return false;

    if (g.permission === "invoice:read:any") return true;
    return g.permission === "invoice:read:own" &&
      invoice.ownerId === ctx.subjectId;
  });

  return allowed ? "ALLOW" : "DENY";
}
```

Key implementation notes:

- `resolvedGrants` must hold grants with **verified provenance and scope**, never self-asserted JSON/body/header claims.
- Role- or group-derived grants lose validity when role/group memberships change; resolved grants must be updated or invalidated by revision.
- Additional ABAC constraints such as resource labels, owner status, risk, explicit `DENY`, or delegation must be **added to real policies**; do not treat this brief snippet as exhaustive.
- Data queries and write operations must bind tenant/object scope, avoiding UI-only or gateway-only checks. Jobs, search, exports, and internal APIs must enforce the same policy.
- When mandatory membership/grant/revision data cannot be verified, **never default to `ALLOW`** (*fail closed*).

### TTLs and tokens do not replace revocation

If a role is removed at 10:00 while an access JWT carries that old role until 10:15, a system trusting only signature/`exp` continues honoring stale privileges throughout that window. Where rapid revocation is required, consult current permission state, versions/epochs, introspection, or an appropriate alternative.

For authorization decision caches, keys must include **subject, action, resource, tenant, and every context attribute affecting the decision**, including policy/grant/ACL revisions when required. Short TTLs shrink staleness windows yet never guarantee instant revocation; test against defined SLAs.

## 10. Service accounts and workloads also suffer privilege creep

A service built to render dashboards later receives export permissions for a temporary migration; the migration finishes, yet the export scope remains. In machine-to-machine environments, such residual rights may:

- Operate via long-lived API tokens or workload identities.
- Span an entire tenant or multiple tenants for setup convenience.
- Be shared across multiple jobs/modules so nobody knows "who still needs" the rights.
- Be reused across CI/CD pipelines or shared service accounts, obscuring audits.

Mitigations:

- **Dedicated workload identity per responsibility**, avoiding a single "super-service account" for all jobs.
- Grant permissions per API/action and resource scope; never let internal services read all data merely for being internal.
- Assign owners, expirations on migration/temporary privileges, revocation workflows, and post-revocation tests.
- Avoid shared long-lived secrets; rotate/revoke credentials using platform capabilities.
- When a service acts **on behalf of a user**, check both **calling service** and **effective subject** under valid delegation to avoid *confused deputy*.

Never remove workload permissions blindly without assessing operational impact; for high-sensitivity rights, narrow scopes or split workloads first before revoking legacy grants.

## 11. Test matrix to detect and prevent privilege creep

Prepare tenants A/B, Alice transferring Finance → Support, Bob remaining in Finance, a project with private documents, `report-worker`, and roles/groups/direct grants.

| Scenario | What to Verify |
| --- | --- |
| Alice transfers departments; Finance role no longer approved | Legacy grant detected/revoked; Finance API denies after effective time |
| Alice remains in group `finance-legacy` | Review catches **indirect path**, never concluding revocation just from removing direct role |
| Alice holds `invoice:export` direct grant from old ticket | Expired or unjustified grant denied; old tokens cannot bypass |
| Alice holds ACL on `DOC-9` after leaving project | Owner review confirms/revokes ACL; do not assume role removal strips ACLs |
| Alice holds tenant A role, tries tenant B | `DENY` without valid grant in B |
| Bob holds two sources granting `invoice:read` | Revoking one source does not falsely mark all effective rights lost |
| Temporary grant issued with `expires_at` | `ALLOW` while valid, `DENY` immediately on expiry per policy even before cleanup runs |
| Reviewer rejects grant | Action ungranted; audit records decision and rationale |
| Alice self-approves admin privilege when SoD forbids | `DENY`; no role assignment created |
| Expired break-glass or missing mandatory justification | Usable by no one; properly audited and alerted |
| `report-worker` keeps using old migration scope | Detected; post-revocation cannot export out-of-scope data |
| Grant revoked while cached decision remains `ALLOW` | Test catches stale cache; denies within defined SLA |
| Unexpired access JWT post-role removal | Current privileges enforced per revocation design; authn not confused with authz |
| IAM/PDP unreachable, unable to verify grants | Fail closed; never grant by guessing |
| Concurrent duplicate revoke requests for same grant | Idempotent outcome; does not emit duplicate `revoked` events for one change |
| Export job created before Alice left tenant | Worker evaluates policy at defined time/scope, never trusting payload as authority |
| Circular/nested group membership evaluation | Does not accidentally over-grant; handles cycles or misconfigurations |
| Non-tenant user retains direct grant | Scope and membership enforced; cannot cross tenant |

### Integration test example (pseudocode)

```typescript
describe("privilege creep after job change", () => {
  it("does not retain Finance export after Alice transfers departments", async () => {
    const fx = await seedUsersRolesTenants();

    // While in Finance: positive baseline for active permission.
    expect(await fx.canExport("alice", "tenant-a")).toBe(true);

    await fx.moveUserToDepartment("alice", "support");
    await fx.reconcileAndRevokeUnneededAccess("alice");
    await fx.awaitAuthorizationRevisionVisible("alice");

    // Verify actual runtime behavior; never inspect role list alone.
    expect(await fx.canExport("alice", "tenant-a")).toBe(false);
    expect(await fx.roleAssignments("alice")).not
      .toContainEqual({ role: "billing-auditor", tenant: "tenant-a" });

    // If permission persists via group/ACL, this test must catch it.
    expect(await fx.effectivePermissionSources(
      "alice", "invoice:export", "tenant-a"
    )).toEqual([]);
  });
});
```

This illustrates a **hypothetical test harness**. Reconciliation must revoke only privileges verified as unneeded by policy/owner review—never assuming all Finance rights are stripped in every organization. Tests must also assert `403`/`404` per contract, zero data reads/exports, zero unauthorized jobs/files, and audits reflecting committed changes.

## 12. Actionable remediation roadmap

An organization carrying legacy privilege debt can execute these steps:

1. **Build an inventory:** gather roles, groups, direct grants, tenant/project memberships, ACLs, service identities, and delegation paths.
2. **Compute effective rights:** evaluate policies across exact tenant/resource/action; surface grant provenance and deny conditions.
3. **Prioritize by risk:** admin roles, bulk exports, sensitive/cross-tenant data access, long-lived credentials, and SoD conflicts.
4. **Reconcile with owners and current duties:** tie HR/workflow events with access certifications; log rationale to keep or revoke.
5. **Revoke under control:** verify actor authority to revoke, commit changes and audits, handle caches/sessions/tokens per SLA.
6. **Test effective access:** test both valid `ALLOW` and post-revocation `DENY` across APIs, repositories, jobs, exports, and tenant data.
7. **Automate lifecycle:** trigger reviews on mover/leaver events, default expirations on exceptions, owner reminders, unapproved-grant detection, and residual-access monitoring.

Useful metrics include **grants lacking an owner**, **expired grants not yet cleaned up**, **sensitive rights lacking current approval**, **time from staff change to revocation**, **broadly scoped high privileges**, and **effective revocation latency**. Avoid using "total role count" as the sole security metric: fewer roles do not necessarily mean fewer effective privileges.

## 13. Applied exercise

A SaaS system has three tenants. Minh transferred from Billing to Support yet still holds `billing-admin` in tenant A. Lan is an auditor for tenant A, holding `invoice:export` via group `audit-team`. A `migration-worker` account holds `document:read:any` across tenants A and B for a finished migration. Minh also holds a direct share on `DOC-42`; Minh's token lives 20 minutes and authorization decisions cache with a 5-minute TTL.

Solve the following:

1. Build an **inventory** for Minh, Lan, and `migration-worker`, detailing source, scope, expiry, owner, justification, and approver per permission.
2. Flag which grants **require review** and why; distinguish unneeded rights from rights retaining a valid purpose.
3. Design **joiner–mover–leaver** rules so future team transfers do not merely append new roles.
4. If `billing-admin` is removed from Minh, explain why you cannot conclude Minh lost all access to `DOC-42`.
5. Describe how to revoke the workload's migration scope without breaking active jobs; which execution points must be checked?
6. Write at least **eight negative tests** covering role removal, group-derived rights, direct ACLs, tenants A/B, stale tokens, stale caches, exports, and async jobs.
7. List audit events proving review, approval, committed revocation, invalidation, and post-revocation access checks.

**Self-check:** a strong solution does more than "delete extra roles"—it accounts for **effective access**, every **grant source**, **tenant/object scope**, **business workflows**, **temporal validity**, and post-revocation test evidence.

## Takeaways

**Privilege creep** happens when privileges accumulate or persist out of proportion to current need. Prevention cannot rely solely on hiding UI features, assigning new roles, or one-off manual audits. Combine **least privilege, explicit role/scope definitions, ABAC and object-level grants, joiner–mover–leaver lifecycles, expirations/JIT, access reviews, auditing, and verifiable revocation**. No matter how clean grant management is, every API, service, worker, and data query must still **check subject–action–resource–context on the server** so an old or mis-scoped grant never turns into unauthorized access.
