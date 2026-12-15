# RBAC Review in IAM Identity Lifecycle Management

## 1. What Is an RBAC Review?

An **RBAC review** (*Role-Based Access Control review*) is a systematic evaluation of whether **roles, role assignments, permissions within roles, and effective access** remain aligned with job duties, authoritative sources, security policies, and permitted timeframes. A review must produce **accountable decisions, corrective actions, and verifiable evidence**—not stop at a manager clicking "Approve."

For example, an employee previously in Sales moves to Finance. IAM added `finance-analyst`, yet the Sales `customer-export` right persisted because the account remained in an old group. An RBAC review must uncover **permission creep**, identify unjustified rights, and track revocation until the actual application blocks customer data export.

Within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, RBAC review ties directly to **Joiner–Mover–Leaver (JML)**: defining initial new-hire access, recomputing access on role shifts, and fully revoking access on termination or contract end. Architecture spans **HRIS/contract registries, Identity Providers (IdP), Single Sign-On (SSO), SCIM, IGA, ABAC, service accounts, auditing**, and reducing residual access.

After this lesson, readers can design a risk-based access review campaign, determine effective access, distinguish **role review** and **access certification**, detect **Segregation of Duties (SoD)** conflicts, route decisions to the right owners, safely execute revocations through connectors, and reconcile final state.

> **Core principle:** A role existing in a catalog or an account holding a "right-sounding" group is not proof that **actual access** complies with RBAC. Inspect direct grants, inherited roles, local rights, and live sessions/tokens.

## 2. Reviewing the RBAC Model: Users, Roles, Permissions, and Sessions

**RBAC** expresses access through roles instead of manually assigning individual permissions per user. The foundational model has three sets:

- **Users/Subjects (`U`)**: managed identities or subjects, including employees, guests, and optionally non-human identities by design.
- **Roles (`R`)**: business responsibility/permission groupings, e.g., `invoice-reviewer` or `crm-reader`.
- **Permissions (`P`)**: rights to execute actions on resources or scopes, e.g., `report:read:finance`.

Two common relations:

- **User Assignment (`UA ⊆ U × R`)**: who holds which roles.
- **Permission Assignment (`PA ⊆ R × P`)**: which permissions each role confers.

**Role hierarchy** lets one role inherit permissions from another. **Constraints** also exist, such as SoD conflicts or forbidding simultaneous activation of two roles.

```mermaid
flowchart LR
    HR["HRIS / Contracts / Owners"] --> IGA["IAM/IGA: policies and approvals"]
    IGA --> UA["User-to-role assignments"]
    UA --> R["Role catalog + hierarchy"]
    R --> PA["Role-to-permission assignments"]
    PA --> E["Effective entitlements"]
    D["Direct grants / local admin / exceptions"] --> E
    E --> APP["Application/API: authorization"]
    APP --> O["Observed access + audit"]
    O --> IGA
```

Real models often combine **RBAC with ABAC**. A role grants invoice reading, while **ABAC** restricts by legal entity, tenant, contract state, data classification, or session assurance level. RBAC reviews must therefore understand **exact access scope**, never guessing from a single role name string.

### RBAC Is Not Synonymous with Group Membership

An **IdP/directory group** may represent a role, yet a group is merely a technical vehicle. If `finance-users` maps to multiple SaaS rights, editing that group impacts multiple systems. Conversely, an app might grant `super-admin` directly, bypassing IAM groups. Both paths belong in the **effective access map**.

## 3. How RBAC Review Differs from Related Activities

| Activity | Core Question | Output |
| --- | --- | --- |
| **Role design/engineering** | Which business roles are needed, with what boundaries and permissions? | Role catalog, mappings, owners, policies |
| **Role review** | Do existing roles still match duties; are their permissions overly broad or duplicated? | Edit/merge/split/retire roles, narrow permissions |
| **User access review/certification** | Does a specific subject still need that role or entitlement? | KEEP/REVOKE/MODIFY/ESCALATE and approvals |
| **SoD analysis** | Do two permissions or roles create a control conflict? | Conflicts, remediation, exceptions, or compensating controls |
| **Provisioning/deprovisioning** | How are grant/revoke decisions applied in target systems? | Modified accounts/roles/groups, execution results |
| **Reconciliation** | Does desired state match actual/effective state? | Drift report and discrepancy resolution |
| **Authentication/SSO** | Has the subject proven control of credentials? | Auth session, tokens/assertions |
| **Runtime authorization** | Is this request allowed on this specific resource? | Permit or deny action |

**Access review** can sit within **Identity Governance and Administration (IGA)**; **role review** focuses on the permission model itself. Both must align: if a role contains overly broad access, having 100 managers confirm "the employee needs this role" **never fixes the flawed role design**.

### Event-Driven vs. Periodic Reviews

- **Event-driven review:** triggered immediately on Joiner, Mover, Leaver, manager changes, contracts, security risks, or role-structure edits.
- **Periodic certification:** scheduled cycles set by internal policy, prioritizing high-risk rights and groups lacking full JML signals.
- **Continuous controls monitoring:** continuously or frequently comparing desired vs. actual access to spot out-of-band rights, orphan accounts, and overdue exceptions.

No single **default review cadence** suits every system. Production, financial, or sensitive data access typically needs tighter cadences and SLAs than public documentation reading; organizations decide based on risk, regulations, and control obligations.

## 4. Review Scope: Beyond Just Who Holds Which Role

To review accurately, enumerate **subjects**, **grant paths**, **decision sources**, and **enforcement points**.

| Target | Example | Commonly Missed Drift |
| --- | --- | --- |
| Human identities | Employees, contractors, guests, rehires | Contract ended yet account remains active |
| Non-human identities | Service accounts, bots, CI/CD workloads | Ownerless or still scoped after app shutdown |
| Business roles | `finance-analyst`, `support-agent` | Overly broad or ownerless roles |
| App entitlements | `approve-payment`, `customer-export` | Direct rights outside the role catalog |
| Groups/directories | LDAP/AD/IdP groups and nested groups | Indirect role inheritance hidden from direct views |
| Cloud and PAM access | Production roles, root/admin, JIT privileged sessions | Standing privileges or unreviewed break-glass |
| ABAC attributes | `partnerId`, `department`, `dataScope` | Stale attributes or untrusted sources |
| Local accounts | Manually created accounts, fallback logins | Unlinked from identity registry |
| Sessions/credentials | SSO sessions, PATs, API keys, OAuth tokens | Old permissions usable via issued tokens |
| Exceptions | Handover access, time-bound incident access | Lacking expiry, owner, or re-review |

**Identify the controlling source of every grant path**: IGA role catalog, IdP groups, LDAP directory, SCIM Groups, direct in-app grants, cloud IAM entitlements, or ABAC policies. Without knowing the source, revoking in one place can be **re-provisioned** by another sync mechanism.

### Two Review Directions

**User → Role → Permission:** What can this person do, why, and is it still needed?

**Role → Permission → User:** Whom does a role change affect, and does it widen data/privileges for many people?

Both directions must be assessed when altering the role catalog. An old role with few holders can still pose huge risk if it grants production write access.

## 5. Data Model and Source of Truth for Reviews

Reviews must not rely on stale spreadsheets or group snapshots lacking capture timestamps. Every access record should bind to **stable identities, sources, timestamps, and relationship types**.

Useful logical entities:

| Entity | Key Fields | Purpose |
| --- | --- | --- |
| `Identity` | `identityId`, subject kind, source key, `lifecycleStatus` | Avoid using email as an immutable key |
| `Employment/Contract` | Unit, manager, sponsor, job code, effective interval | Business basis for computing access |
| `RoleDefinition` | `roleId`, description, owner, risk, status, version | Proves role is governed |
| `RolePermission` | `roleId`, `permissionId`, scope, validity | Inspects permissions inside roles |
| `RoleAssignment` | `identityId`, `roleId`, grant source, approver, expiry | Inspects who holds which role |
| `DirectGrant` | account, entitlement, owner, reason, expiry | Detects access outside RBAC |
| `RoleHierarchy` | parent/child roles, inheritance policy | Computes effective permissions |
| `ReviewDecision` | campaign ID, reviewer, decision, basis, due date | Tracks certification |
| `Execution/Observation` | target ID, connector action, readback, timestamp | Proves actual access changed |

In real systems, role or group names can change. **Stable IDs and versions** distinguish renames from new privileges; during tenant migrations or identity merges, check mappings instead of matching identical usernames/emails blindly.

The **authoritative source** for `employmentStatus` is typically HRIS; for guests, the sponsor/contract; for roles and permissions, business/app owners; for actual accounts, the target application. **Having data does not make a system authoritative for every attribute.**

## 6. Effective Access: Only Evaluating Effective Rights Reveals Risk

Users assigned a basic role may hold extensive extra privileges via **nested groups, direct grants, local administrators, alternate accounts, exceptions, inherited permissions, or stale-claim sessions**.

Example:

```text
identityId: id-1042

Current assignments:
  direct role: finance-report-reader
  directory group: office-employees
  nested group: office-employees -> legacy-ops
  SaaS direct grant: customer-export
  privileged exception: cloud-admin (expiresAt: 2026-11-24)

Effective permissions may include:
  finance-report:read
  intranet:login
  legacy-system:write
  customer:export
  cloud:* (within exception scope)

Desired state after Mover:
  finance-report:read
  intranet:login
```

Reviewing only the first two assignments would miss `customer-export`, `legacy-system:write`, and special cloud rights.

### Read Permissions with Exact Target Semantics

Simple set union is only a **mental model**. In reality:

- Role hierarchies can expand permissions or apply constraints.
- **Deny rules** or ABAC conditions can restrict existing grants.
- Direct grants, org-level policies, synced groups, and resource permissions may all interact.
- Issued sessions or access tokens may carry unrefreshed claims; apps evaluate validity per their own mechanisms.
- `report:read` for tenant A **is not equivalent** to `report:read` across all tenants.

Describe an entitlement as **(action, resource, scope, effect, conditions, source)** rather than a lone permission string. If an app has `allow`/`deny` rules or its own policy engine, verify **effective outcomes** under its rules.

### Never Measure Access Solely by Group Membership

Removing a user from SCIM Group `sales-readers` does not guarantee loss of access if a direct grant `sales-report:read` remains. Reviews must connect **group → role → permission → application effective access** and reconcile post-revocation.

## 7. Roles, Responsibilities, and Separating Approval Authority

RBAC reviews are governance activities, not solely IT chores. Participants must decide strictly within **their proper authority**.

| Participating Role | Appropriate Responsibility |
| --- | --- |
| **Business role owner** | Confirms role purpose, eligible audience, and ongoing need |
| **Application owner** | Attests role-to-entitlement mappings and change impact |
| **Data/resource owner** | Defines who may read/edit/approve specific data and scopes |
| **Manager / sponsor** | Confirms user/guest job need within reporting scope |
| **IGA/IAM team** | Runs campaigns, review data, policies, revoke/grant orchestration, reconciliation |
| **Security/Compliance** | Defines risk, SoD, exceptions, quality oversight, and audits |
| **Connector/Platform owner** | Executes changes in IdP, LDAP, SCIM, SaaS, cloud, PAM |
| **Auditor** | Inspects evidence and required independence; never self-approves own access |

**Do not hand total decision power to someone with a conflict of interest.** For instance, someone holding `payment-approve` must not be the sole certifier confirming they still need it when policy requires independent control. Sensitive privileges need appropriate owners and extra review/approval.

### Who Is Accountable for Access Originating Elsewhere?

If IGA grants only `finance-reader` while an app admin directly assigns `tenant-admin`, the review system must surface **grant source** and route remediation to the application owner. Responsibility cannot be dumped on HRIS merely because it is the identity source.

## 8. When to Trigger RBAC Reviews

A sound review program combines **authoritative triggers** with risk-based periodic evaluations.

| Trigger | Why Review Is Needed | Priority |
| --- | --- | --- |
| **Joiner** | Initial roles must match job/sponsor and effective date | Prior to provisioning or at start time |
| **Mover** | Old rights accumulate easily; new roles may cause SoD conflicts | Before/at role transition per policy |
| **Leaver** | Must revoke accounts, rights, and residual access paths | Per revocation SLA and risk tier |
| **Rehire** | Never auto-restore all historical grants | Before reactivating account |
| **Manager/sponsor change** | Business need and accountable approver changed | Recheck related access |
| **Role definition change** | One edit can impact hundreds of holders | Impact analysis prior to rollout |
| **Adding sensitive apps/data** | Old rights become riskier as scope expands | Before provisioning/launch |
| **SoD conflict or out-of-band grant** | Signals policy error or control breach | Handle per severity |
| **Privileged/break-glass access** | High risk even with few holders | Dedicated time-bound and event reviews |
| **Partner contract expiration** | Guests may stay active even if home IdP still allows login | When contract source confirms |
| **Workload owner/shutdown change** | Service accounts risk becoming orphans | When service registry updates |
| **Certification cycle** | Catches stale access, out-of-band rights, obsolete roles | Per policy cadence |

**Long login inactivity** can be a review signal, yet is insufficient alone to wipe all roles: standby accounts or seasonal workflows may rarely log in while still serving approved duties. Conversely, **frequent logins** do not prove access complies with policy.

## 9. RBAC Review Workflow: From Data to Revocation

```mermaid
flowchart TD
    A["Trigger JML / periodic / risk alert"] --> B["Scope campaign + owner + cutoff snapshot"]
    B --> C["Collect identities, roles, groups, direct grants"]
    C --> D["Compute effective access + provenance"]
    D --> E["Compare desired vs observed + SoD + risk"]
    E --> F["Appropriate reviewer: owner / manager / data owner"]
    F --> G{"Decision?"}
    G -->|KEEP| H["Retain with justification and review expiry"]
    G -->|REVOKE / MODIFY| I["IGA orchestration: revoke or adjust scope"]
    G -->|ESCALATE| J["Approval, time-bound exception, or investigation"]
    I --> K["SCIM / IdP / SaaS / PAM / Cloud"]
    K --> L["Readback + runtime authorization check"]
    H --> M["Audit and reporting"]
    J --> M
    L --> N{"Desired state reached?"}
    N -->|Reached| M
    N -->|Not reached| O["PARTIAL / retry / owner + deadline"]
    O --> L
```

Campaigns should lock a **data snapshot (*snapshot/cutoff*)** so reviewers know which point in time they evaluate. Meanwhile, the orchestrator must never let an old review decision overwrite **a newer Leaver event or updated role policy** arriving mid-campaign.

### Step 1 — Define Scope and Risk Tier

Select apps, tenants, roles, subject groups, deadlines, owners, reviewers, and completion criteria. Prioritize roles permitting financial writes/approvals, data exports, production cloud, sensitive data systems, external users, and ownerless accounts.

### Step 2 — Collect Data and Grant Provenance

Pull the role catalog from IGA, accounts from registries/IdP, groups from directory/SCIM, direct grants from each app, and special rights from PAM/cloud. Record **timestamps and sources**, since sync and replication lag can skew data.

### Step 3 — Compute Effective State and Desired State

From business roles, job codes, engagement types, contracts, and policies, determine **what access should exist**. From app/connector data, determine **what access actually exists**, along with grant paths and scopes.

### Step 4 — Detect Discrepancies and Conflicts

Generate lists of: missing access, excess access, ownerless roles, Leavers retaining access, SoD conflicts, overdue exceptions, unapproved direct grants, and unclear mappings. Tag risk levels and decision makers.

### Step 5 — Reviewers Make Informed Decisions

Reviewers must see **role descriptions, effective permissions, impacted data/resources, the user's job justification, grant source, and expiry**. For dangerous rights, showing only a technical group name is inadequate.

### Step 6 — Execute and Read Back

REVOKE/MODIFY decisions trigger workflows to IdP/SCIM/APIs/PAM. Even after connectors report success, read back target state, check **actual effective access**, and handle related sessions/tokens as needed.

### Step 7 — Audit and Close

Store decisions, justifications, reviewers, execution evidence, final state, and exceptions. **Never mark complete** while mandatory revocations remain `PARTIAL` or unverifiable.

## 10. Building an Easily Reviewable Role Catalog

RBAC reviews only work when roles have stable descriptions and accountable owners.

| Field | Example | Why |
| --- | --- | --- |
| `roleId` | `FINANCE_REPORT_READER` | Stable key independent of display name |
| `businessPurpose` | Read financial reports by legal entity | Reviewers understand business need |
| `ownerId` | Designated business role owner | Clear accountability |
| `permissionSet` | `report:read` on `legalEntity=VN` | Defines actual permissions and scope |
| `eligibilityRule` | Finance employees with matching job code | Restricts role to intended audience |
| `riskTier` | High when involving sensitive data | Sets priority, frequency, approvals |
| `sodConstraints` | Incompatible with `PAYMENT_RELEASE` | Prevents conflicts |
| `defaultDuration` | Tied to employment; exceptions time-bound | Avoids non-expiring access |
| `systemMappings` | IdP groups, SaaS roles, cloud policy refs | Tracks enforcement paths |
| `lifecycleStatus` | Draft/Active/Deprecated/Retired | Blocks use of retired roles |
| `version` | `v12` | Impact analysis before editing roles |

### Role Explosion and Role Mining

**Role explosion** occurs when organizations spawn too many near-identical roles or turn every department/project/resource variant into a separate role. Reviewers lose comprehension and approve out of habit. **Role mining** from current permissions can suggest roles, yet **current permissions must never be assumed right**: datasets often contain past over-provisioning.

A role cleanup workflow should:

1. Find roles with zero users or no owner.
2. Identify roles overlapping heavily in permissions under different names.
3. Inspect overly broad roles splittable into read/write/approve or resource-scoped rights.
4. Assess impact on users, permissions, and SoD prior to edits.
5. Migrate to new roles via plans with readback and policy-safe rollback.
6. Retire old roles and block connectors/groups from re-provisioning them.

**Do not merge roles merely for similar names or 80% permission overlap** when the remaining 20% involves payment approval or confidential data.

## 11. Analyzing Permissions Under Least Privilege

**Least privilege** requires subjects to hold only the **minimum access necessary** for approved duties, within appropriate scope and duration. Role reviews ask not only "do they need this system?" but "which actions, on which data, until when?"

Example:

| Role | Initial Access | Finding | Improvement |
| --- | --- | --- | --- |
| `support-agent` | Read all tickets, export all customers | Export unneeded for Tier 1 support | Split `ticket:read:assigned` and approval-gated export |
| `finance-analyst` | Read and edit all invoices | Needs reporting only | Separate `report:read` from `invoice:write` |
| `project-admin` | Manage entire tenant | Administers one workspace only | Scope by `projectId`; time-bound role |
| `data-engineer` | Standing production access | Needs edits only during releases | Time-bound PAM/JIT grants |
| `external-reviewer` | Can read other partners' docs | Lacks tenant isolation | Enforce ABAC `partnerId` and resource checks |

**Recent access logs are a signal, not sole proof**. If a permission went unused for 90 days, review it; do not blindly assume it is unneeded if it serves periodic tasks or emergency recovery. Conversely, frequent use does not prove the right complies with policy.

### Evaluating Resource-Level Permissions

If `reports-reader` reads data per legal entity, verify how the app enforces `report.legalEntity` or `tenantId`. Never treat SSO authentication or group membership as sufficient proof for reading all resources. **RBAC defines a permission bundle; ABAC or resource authorization constrains effect per object and context.**

## 12. Reviewing SoD: Static, Dynamic, and Indirect Conflicts

**Segregation of Duties (SoD)** prevents one subject from controlling all sensitive steps of a process. Variants include:

- **Static SoD (SSD):** forbids **assigning** conflicting role combinations to one user, e.g., vendor creation and approval.
- **Dynamic SoD (DSD):** certain roles may coexist in assigned lists yet **cannot be activated or used simultaneously in one session/context** per policy and platform capability.
- **Transaction/contextual SoD:** enforces separating preparer and approver on **the exact same transaction**, requiring in-app checks beyond the role catalog.

Example:

```text
SoD rule: NO_SAME_PERSON_CREATE_AND_APPROVE_PAYMENT

Conflicting permissions:
  payment:create
  payment:approve

Effective permissions of user id-518:
  via ROLE_ACCOUNTS_PAYABLE -> payment:create
  via nested GROUP_LEGACY_FINANCE -> payment:approve

Finding:
  SOD_CONFLICT (even though direct roles omit "PAYMENT_APPROVER")
```

Reviews must expand nested roles/groups, direct grants, temporary roles, and admin privileges. If an actor can **self-assign roles**, that escalation path must also be evaluated even when their current roles look clean.

### Conditional SoD Exceptions

Incidents or small teams may require temporary exceptions. Workflows must record **reason, transaction scope, independent approver, expiration, compensating controls, and post-use audit evidence**. Never create non-expiring exceptions that become a shadow policy.

When transitioning between conflicting roles, you may need to **revoke the old role before granting the new one**. Do not blindly apply "always grant first, revoke later" to every Mover.

## 13. Reviewing Privileged Access and Break-Glass Accounts

Privileges such as `tenant-admin`, `production-deploy`, reading secrets, editing IAM policies, altering audit logs, or granting access to others demand separate scrutiny given their higher blast radius.

**Key checks:**

- Account owner, business role, privilege purpose, and covered systems/resources.
- Does access stand permanently or can it convert to **just-in-time (JIT) privileged access**?
- Approval flow, phishing-resistant MFA, device posture, and authentication assurance.
- Do role-granting, policy-editing, or log-control rights create SoD conflicts?
- Do privileged sessions/credentials/PATs/API keys have TTLs, rotation, vaulting, auditing, and Mover/Leaver revocation?
- Are privileges assigned directly in cloud/SaaS pulled into IGA reviews?

### Break-Glass Accounts

**Break-glass** is emergency access used when normal admin paths fail—never a daily admin account. Reviews should verify:

1. Clear owner and purpose; users never casually share secrets.
2. Credentials protected; privileges and activation conditions appropriate.
3. Usage alerts, auditing, and post-incident reviews exist.
4. Controlled testing verifies the account actually works in emergencies.
5. Break-glass lifecycle is not hard-tied to a single employee's account.

**Do not auto-delete break-glass accounts merely for long login inactivity.** Still, enforce owners, existence criteria, privilege controls, and strict review schedules.

## 14. Joiner: Reviewing Roles Before and After Initial Provisioning

For **Joiner**, HRIS or contract sources confirm an eligible newcomer. Identity proofing/enrollment binds the right person to the IAM profile, while IGA determines **default roles** by job code/unit and **add-on rights** by approval.

A sound plan:

1. Confirm canonical identity and `effectiveAt`; avoid duplicate creation from existing emails/usernames.
2. Define the **birthright access** catalog genuinely needed for each worker group.
3. Check role eligibility, least privilege, and SoD **prior to provisioning**.
4. Approve non-default access with owners and durations.
5. Provision via IdP/LDAP/SCIM/APIs; do not activate sensitive permissions before permitted dates.
6. Read back roles and entitlements at targets and reconcile against policy.
7. Monitor accounts created without complete groups/permissions; never falsely report Joiner complete.

**Joiner reviews do not require manual certification campaigns for every baseline permission** if automated policies are approved and well-controlled. Still, review baseline assignment policies periodically so their scope does not silently creep.

## 15. Mover: Epicenter of Privilege Accumulation

**Mover** is when old permissions are most commonly left behind. Employees switch departments, roles, legal entities, projects, or managers; HRIS updates while apps retain old roles directly assigned years ago.

Example:

```text
Before Mover:
  ROLE_SALES_AGENT
  ROLE_COMPANY_EMPLOYEE
  DIRECT_GRANT_CUSTOMER_EXPORT

Desired after Mover:
  ROLE_FINANCE_ANALYST
  ROLE_COMPANY_EMPLOYEE

To grant:
  ROLE_FINANCE_ANALYST

To revoke:
  ROLE_SALES_AGENT
  DIRECT_GRANT_CUSTOMER_EXPORT

To keep:
  ROLE_COMPANY_EMPLOYEE
```

A Mover review must verify **both role type and actual grant path**. If export was granted directly in CRM, removing `ROLE_SALES_AGENT` from an IdP group will not clear the direct grant.

### Effective Timing and Handover

Handover exceptions keeping old access for a few days need an **owner, scope, expiration date, SoD check, and automated revocation**. If old and new rights violate SoD, enforce explicit revoke/grant ordering policies; never abuse "handover periods" to leave conflicts open indefinitely.

### Sessions Holding Old Permissions

When roles change, existing OIDC/SAML sessions or issued access tokens may retain old claims. Reviews must clarify which systems need **session invalidation, step-up, refresh-token revocation, shorter TTLs, or runtime permission checks**. SCIM group updates do not automatically invalidate existing JWTs.

## 16. Leaver, Expired Guests, and Rehire: Reviewing Until No Access Paths Remain

For **Leaver**, the security objective is not merely "removing roles from a list," but **preventing unauthorized access** across relevant systems.

| Component | What to Review / Revoke |
| --- | --- |
| IdP/Directory | Account disabled per supported mechanism; unjustified groups and roles |
| SCIM/SaaS | Local accounts, SCIM Groups, roles, and direct in-app grants |
| SSO/sessions | IdP sessions and per-RP/SP sessions; never assume one logout clears all |
| OAuth/APIs | Refresh tokens, PATs, API keys, and still-accepted access tokens |
| Cloud/PAM | Privileged roles, JIT grants, privileged sessions, credentials |
| Guest/B2B | Sponsor, host-side contract, local entitlements, and expiry |
| Service identities | Actual owners and workloads; never delete running services by mistake |
| Data | Handover/retention per policy prior to account deletion if needed |

A **guest** may continue authenticating via a partner IdP after their contract with the host organization expires. The resource-owning organization must still **disable the guest and revoke internal roles**, rather than waiting for the partner to delete the home account.

**Rehire** is not flipping all past roles back on. IAM must verify identity correlation and the new engagement period, compute desired roles from current policies, verify credentials/recovery, and strip stale unapproved rights.

### Late or Replayed Leaver Events

If a Mover `sourceVersion=20` arrives after processing Leaver `sourceVersion=22`, the orchestrator must never apply the stale decision to re-grant access. Reviews/connectors must query the latest authoritative state and **lifecycle generation** on rehire, never trusting event arrival order.

## 17. RBAC Reviews for Service Accounts and Workloads

Service accounts usually lack HRIS managers and can hold long-lived rights in cloud, databases, or integration apps. RBAC reviews for **non-human identities (NHIs)** rely on **service registries, workload owners, purposes, environments, and dependency flows**.

For example, `svc-invoice-sync` reads an invoice queue and writes reports to object storage. The original engineer who created it leaves, yet the workload must continue running. Proper review must:

1. Verify the service is still active; assign a new primary/backup owner.
2. Inventory groups, roles, API scopes, certificates, secrets, and trust conditions.
3. Check for out-of-purpose rights, e.g., `storage:delete-all` unneeded for writing reports.
4. Narrow scope, migrating to managed identities or workload federation where appropriate.
5. Plan credential rotation/revocation when owners or environments change.
6. When the workload retires, deprovision roles/credentials and reconcile actual access.

**An employee owner's Leaver is not the workload's Leaver.** Conversely, a decommissioned workload retaining cloud admin or valid API keys represents residual access risk.

### Workload Roles Need Context Constraints

In workload federation models, roles can bind to **issuer, audience, subject, repo, branch, namespace, service account, or environment**. Reviews must inspect **trust conditions**, not just a `CI_DEPLOY_ROLE` name; if a trust policy allows any job across an org to assume a production role, scope is too broad regardless of how neat the role name looks.

## 18. RBAC Reviews Across IdP, SSO, SCIM, and ABAC Architecture

Enterprises typically enforce access across multiple layers:

```mermaid
sequenceDiagram
    autonumber
    participant H as HRIS/Contract
    participant G as IAM/IGA + Review
    participant I as IdP / Directory
    participant S as SCIM / SaaS
    participant A as Application / API
    H->>G: Versioned Joiner/Mover/Leaver event
    G->>G: Compute roles and permissions per policy
    G->>G: SoD, owner review, approve/revoke
    G->>I: Update groups/accounts by role
    G->>S: SCIM/API create/modify/disable
    I-->>A: Sign-in result via OIDC/SAML
    A->>A: Check RBAC/ABAC per resource
    S-->>G: Readback User/Group/entitlements
    A-->>G: Observed access and audit
    G->>G: Reconciliation / exceptions
```

**IdP/Directory** stores groups; **SCIM** syncs Users/Groups; **SSO** delivers authentication results; **Application RBAC/ABAC** enforces decisions. These components do not substitute for one another.

| Review Event | Orchestration Change | Why Additional Verification Is Needed |
| --- | --- | --- |
| Role removed in IGA | Revoke decision created | Connector may not have executed yet |
| IdP group removed | Directory group membership changed | SaaS may lag in sync or keep direct grants |
| SCIM PATCH Group succeeded | Provider reported membership update | App may cache rights or map another group |
| SSO login succeeded | User passed authentication | Does not prove role remains allowed |
| Token signature valid | Token unexpired cryptographically | Access may have been revoked post-issuance |
| ABAC denies resource | Resource blocked at runtime | Does not delete flawed catalog grants until policy updates |

### Example Removing a Member via SCIM

A connector may use SCIM PATCH **if supported by the service provider** to remove a user from a Group:

```http
PATCH /scim/v2/Groups/sp-group-sales HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <TEST_OR_CONNECTOR_TOKEN>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "remove", "path": "members[value eq \"sp-user-518\"]"}
  ]
}
```

This request is **illustrative**, containing no real token. Obtain exact Group/User IDs from the provider and verify `ServiceProviderConfig`, schemas, and PATCH/valuePath support. Afterward, GET the Group or trusted observed-state source and verify app access; **HTTP 2xx alone does not prove access was actually revoked**.

## 19. Access Certification Campaigns: Preparation, Decisions, and Closure

Periodic access review campaigns use **certification campaigns** listing **review items**. To enable meaningful decisions, avoid exporting bare `userName, roleName` tables.

Each item should include:

- `identityId`, JML status, manager/sponsor, and subject kind.
- Application/tenant/resource, stable role/permission ID, scope, and grant source.
- Role owner, risk tier, SoD conflicts, recent usage signals if available.
- Grant date, approver, expiration, and prior review decisions.
- Business workflow context and expected impact if revoked.
- Decisions `KEEP`, `REVOKE`, `MODIFY`, `ESCALATE`, or `NEEDS_INFO` per workflow.
- Deadline, accountable party, execution/readback evidence, and exceptions if any.

### Decisions Should Carry Clear Meaning

| Decision | Valid Condition | Next Action |
| --- | --- | --- |
| **KEEP** | Justified need, right scope, policy-compliant | Store reason, review expiry, owner |
| **REVOKE** | No longer needed or disallowed entitlement | Issue revoke command and read back |
| **MODIFY** | Access needed yet scope or duration too broad | Update role/attributes/permissions per decision |
| **ESCALATE** | SoD conflict, unclear owner, or missing data | Route to responsible approver/team |
| **EXCEPTION** | Approved special basis, risk/compensating control | Record expiry and re-review schedule |
| **NO_DECISION** | Reviewer unresponsive or overdue | Remind, escalate; never auto-treat as KEEP |

**Never default to "no response = keep access."** For elevated privileges, overdue campaigns need escalation and policy-driven handling. Equally, **auto-revoking everything on deadline** requires weighing outage risk, approvals, and resource classification; avoid one rigid rule for every role.

### Decision Quality Controls

Reviewers are prone to **rubber stamping**—approving hundreds of items unexamined. Systems should highlight sensitive rights, require justifications for exception keeps, prioritize high-risk items, block self-review, and audit independent samples per policy.

## 20. Auditable Review Data Model

Below is **illustrative business data**, not a standard schema for SCIM, OIDC, or a specific IGA product.

```json
{
  "campaignId": "rbac-review-2026q4",
  "reviewItemId": "review-item-8041",
  "identityId": "id-518",
  "identityType": "EMPLOYEE",
  "lifecycleStatus": "MOVER",
  "sourceEvent": {"id": "hr-mover-104", "version": 22},
  "targetSystem": "finance-saas",
  "targetAccountId": "sp-user-518",
  "roleId": "INVOICE_APPROVER",
  "roleVersion": "v6",
  "grantSource": "DIRECT",
  "scope": {"legalEntity": "VN", "actions": ["invoice:approve"]},
  "observedAt": "2026-11-23T09:00:00+07:00",
  "riskTier": "HIGH",
  "sodConflictRefs": ["SOD_04"],
  "reviewerRef": "owner-finance-controls",
  "decision": "REVOKE",
  "reasonCode": "NO_LONGER_JOB_RELATED",
  "decisionAt": "2026-11-23T10:15:00+07:00",
  "execution": {
    "state": "PARTIAL",
    "requestId": "revoke-918",
    "verifiedAt": null
  },
  "policyVersion": "access-governance-v9"
}
```

This example shows **a decision made while execution remains partial**. Never mark an item complete just because `decision=REVOKE` while the privilege persists in the app. `verifiedAt` is populated only after readback or equivalent state verification.

**Data minimization:** store reference IDs, roles/permissions, and necessary evidence; never copy passwords, access tokens, identity documents, full HR files, or unnecessary personal attributes into certification reports.

## 21. Pseudocode Evaluating and Remediating a Review Item

The snippet below shows how to connect **events, desired access, observed state, and reviewer decisions** while preventing stale overwrites.

```text
reviewAndRemediate(identityId, targetSystem, reviewItem):
    assert reviewItem.isFromAuthorizedCampaign()
    assert reviewerHasAuthorityForScope(reviewItem.reviewer, targetSystem)
    assert reviewerIsIndependentWhenRequired(reviewItem)

    currentIdentity = identityRegistry.loadCurrent(identityId)
    currentPolicy = policyRegistry.loadApprovedVersion()

    if reviewItem.snapshotIsStaleComparedTo(currentIdentity):
        return REFRESH_AND_REVIEW_AGAIN

    desired = policyEngine.computeDesiredEntitlements(
        identity=currentIdentity,
        target=targetSystem,
        policy=currentPolicy
    )

    observed = connector.readAllRelevantGrants(
        identityId, targetSystem, includeDirect=true, includeInherited=true
    )

    effective = entitlementResolver.expandAndEvaluate(observed)
    finding = compareScopeAndProvenance(effective, desired)

    if finding.requiresSoDResolution():
        return ESCALATE_WITH_DEADLINE

    decision = reviewItem.approvedDecision()
    if decision == KEEP:
        require justificationAndValidityWindow(reviewItem)
        audit.recordConfirmedAccess(reviewItem, effective)
        return CERTIFIED

    if decision == REVOKE or decision == MODIFY:
        assert decisionStillCompatibleWithCurrentPolicy(decision, desired)
        plan = buildSafeChangePlan(decision, observed, desired)
        ledger.recordPlanAndIdempotencyKey(plan)
        connector.executeWithLeastPrivilege(plan)

        observedAfter = connector.readBackCurrentState(identityId, targetSystem)
        if applicationEffectiveAccessMatchesExpected(observedAfter, desired):
            ledger.markVerified(reviewItem)
            audit.recordDecisionAndEvidence(reviewItem)
            return VERIFIED

        ledger.markPartialWithOwnerAndDeadline(reviewItem)
        return PARTIAL

    return ESCALATE_OR_NEEDS_INFO
```

This is **conceptual pseudocode**, not an IGA API. Real deployments must detect nested groups, deny policies, transaction constraints, out-of-connector grants, and runtime access via app-appropriate mechanisms.

### Three Important Caveats

1. **Never execute decisions from stale snapshots** if HRIS or policy just changed. Refresh data and re-confirm with reviewers when needed.
2. **Never mechanically roll back access** if revoking an old role to satisfy SoD succeeded and granting the new role failed. Resolve according to current desired state and risk.
3. **Never treat `KEEP` as a new provisioning grant**. If a review discovers a missing grant yet the reviewer picks KEEP, route through a separate request/approval flow before provisioning.

## 22. Post-Review Reconciliation: Decisions Are Not Enough—Measure Observed State

RBAC reviews often fail at the final mile: reviewers requested revocation, yet nobody verified the privilege disappeared.

| Desired State | Observed State | Assessment and Action |
| --- | --- | --- |
| Employee no longer holds Sales role | IdP group removed; SaaS direct grant stays | `PARTIAL`; remediate directly in SaaS |
| Guest expired | Home IdP still authenticates; local guest active | Block guest under host organization's contract |
| Finance role read-only | API permits editing invoices | Authorization/mapping bug needing resource-server fix |
| Privileged access expired | PAM session remains active | Revoke session/grant per product and verify |
| Service account retired | API key still accepted | Revoke credentials and service rights |
| Role retired | Connector auto-reassigned old role | Fix grant source, sync policy, recheck next sync |
| Reviewer chose REVOKE | Ticket "Closed" without readback | Insufficient evidence; reopen remediation |
| Target system offline | No reliable observed state | `BLOCKED/PARTIAL`, compensating controls, escalation |

### Controlling Duplicate Events and Race Conditions

Distributed systems can receive grant/revoke requests multiple times. Track `requestId`, source event version, effective time, target resource ID, policy version, and **idempotent execution**. After API timeouts, read back target state before resending create/edit calls; avoid spawning duplicate roles on conflict. For concurrent requests, use serialization/ETags or appropriate concurrency control.

**Reading from a replica** may miss updates due to eventual consistency. Define reconciliation SLAs, bounded retries, and check **authoritative access sources**. Never treat "one retry showed nothing yet" as proof a role was deleted.

## 23. Common Design Mistakes and Tricky Cases in RBAC Reviews

| Issue | Why Dangerous? | Remediation |
| --- | --- | --- |
| **Overly broad roles** | One role grants unrelated permissions | Role engineering, split permissions, impact checks |
| **Ownerless roles** | Nobody validates purpose and edits | Assign owners, review, or retire roles |
| **Reviewers see only group names** | Unaware of what permissions a group confers | Display actual permissions and scopes |
| **Hidden direct grants** | Removing role leaves access intact | Inventory in-app entitlements, track provenance |
| **Unexpanded nested groups** | Inherited permissions invisible | Role/group graph traversal and cycle checks |
| **Email or DN changes** | Wrong user correlation, duplicate accounts | Stable IDs and mapping verification |
| **Mover privilege creep** | Adds new rights without subtracting old | Desired/actual diff and revocation |
| **Group sync re-grants access** | Manual fixes overwritten by connector | Fix at the authoritative grant source |
| **Stale JWT/session** | Old rights usable despite role changes | TTL/revocation, re-evaluate authorization |
| **Habitual approvals** | Campaigns close without reducing risk | Risk-based review, reason codes, independent checks |
| **SoD checks only direct roles** | Indirect access creates conflicts | Compute effective permissions and transaction SoD |
| **Forgotten break-glass** | Emergency rights turn standing | Owners, alerts, testing, and audits |
| **Ownerless service accounts** | Unaccountable residual machine access | Service registry, reassignment, separate review |
| **Stale events after Leaver** | Re-provisions terminated user access | Versioning/generations and state checks |
| **Skipping reconciliation** | REVOKE decided yet access unchanged | Readback, partial tickets, SLAs, and owners |

### Cases Requiring Conditional Decisions

**1. User needs temporary handover access.** Set expiry, scope, owner, and SoD check; never retain indefinitely or skip milestone revocation.

**2. A role has 0 users yet serves emergency recovery.** Do not delete unconditionally; confirm owner, standby purpose, and usage scenarios.

**3. Data-export right absent from role catalog.** Likely a direct grant or app policy; flag `UNMANAGED_ENTITLEMENT`, verify provenance, and resolve—never assume valid.

**4. Employee leaves while a service account they created keeps running.** Transfer ownership, narrow rights, and rotate credentials if needed; do not disable production workloads solely because the former owner left.

## 24. Auditing, Evidence, and Review Quality Metrics

Reviews may support internal assessments, investigations, or compliance mandates. **Evidence must prove both decisions and execution.**

### What the Audit Trail Should Contain

- Campaign ID, scope, snapshot timestamp, role catalog, and policy version.
- `identityId`, target account ID, role/permission ID, scope, grant source, JML state.
- Reviewer, authority, timestamp, decision, business basis, and escalation history.
- SoD findings, exceptions, compensating controls, owners, and expirations.
- Grant/revoke request IDs, connectors, per-target states, and errors.
- Readback of effective app access, verification time, and reconciliation outcome.
- Retention rules, report-viewing permissions, and PII masking controls.

**Never log passwords, bearer tokens, private keys, or unnecessary sensitive details in review evidence.** Reports listing identities and admin privileges are sensitive assets: protect and share only on a need-to-know basis.

### Useful Metrics

| Metric | Meaning |
| --- | --- |
| **Certification completion rate** | Share of items with valid decisions; separated from remediation |
| **Remediation verified rate** | Share of REVOKE/MODIFY with readback confirming final access |
| **Excess entitlement count** | Unjustified rights outside desired state |
| **Leaver with active access** | Terminated subjects retaining unauthorized access paths |
| **Mover privilege creep rate** | Share of Movers keeping old roles or excess scopes |
| **SoD conflict backlog** | Unresolved conflicts, categorized by risk and age |
| **Ownerless roles/accounts** | Roles/accounts lacking authoritative owners |
| **High-risk exception overdue** | Privileged rights retained past review deadline |
| **Review decision age** | Lag from snapshot/decision to action, surfacing stale decisions |
| **Privileged standing access** | Elevated rights held permanently rather than on demand |
| **Direct-grant visibility** | Share of apps able to inventory grants outside groups |
| **Reconciliation drift** | Differences between desired and actual/effective access |
| **False-positive/false-negative findings** | Policy and data-source quality in detecting discrepancies |

**Never equate 100% Approved items with RBAC program success.** If out-of-scope rights, SoD breaches, and active Leavers remain, high administrative completion proves no risk reduction. Tie evaluations to **fixed bad access, remediation time, and final evidence**.

## 25. Real-World Scenario: Mover, SoD, and Residual Access Across Apps

An enterprise runs HRIS, IAM/IGA, IdP SSO, a directory for groups, and two SaaS apps: CRM and Finance ERP. Employee **Lan** has `identityId=id-518`, starting in Sales and later moving to Finance.

### Phase A — Pre-Transfer Baseline

HRIS confirms Lan is an active employee. IGA records `SALES_AGENT` and `EMPLOYEE_BASIC`. Directory holds group `sales-team`. CRM also retains a **direct grant** `customer-export` issued by an app admin for an earlier campaign. The review gathers a snapshot and notices this grant sits outside the role catalog, lacks an expiration, and has no current owner approval.

**Finding:** the role catalog describes only part of effective access. Data-export access requires separate scrutiny beyond group names.

### Phase B — Effective Mover

HRIS emits Mover to Finance with `sourceVersion=22`. IGA computes permissions:

```text
Desired after Mover:
  EMPLOYEE_BASIC
  FINANCE_REPORT_READER
  INVOICE_REVIEWER

Must revoke:
  SALES_AGENT
  customer-export (direct grant)

Must not grant without extra control:
  PAYMENT_RELEASE (SoD with INVOICE_REVIEWER per policy)
```

The Finance role owner confirms report reading and invoice review; the data owner denies disbursement rights. SoD checks both inherited groups and direct grants. Any CRM handover exception, if needed, requires a clear owner and expiry.

### Phase C — Execution via IdP/SCIM and Partial Detection

Provisioning removes Lan from the Sales group in IdP/directory, adds the Finance Group via SCIM, and revokes the direct CRM permission. IdP and SCIM connectors report success. However, the CRM API times out while removing `customer-export`. IAM **refuses to claim access is gone**; reading back CRM still shows the direct grant, leaving the workflow `PARTIAL`.

The app team resolves the request by correlation ID, confirms grant removal, and verifies no alternate grant paths exist. If CRM holds an old session carrying export rights, the app re-evaluates authorization or executes appropriate session/token measures.

### Phase D — Certification and Audit

The business role owner confirms Finance roles fit duties; the data owner confirms no disbursement rights exist; the app owner confirms the CRM direct grant is gone. Evidence links the HRIS event, role catalog version, reviewer decisions, API calls, and final access state in CRM/Finance.

**Outcome:** a successful review proves not only that Lan holds Finance roles, but also **that Lan holds no out-of-policy Sales access**, zero SoD conflicts exist, all grant paths are governed, and no orphan accounts/rights linger.

### Phase E — Subsequent Leaver

When Lan leaves the company, HRIS emits a newer Leaver event. IAM disables the IdP and target accounts, revokes entitlements, handles live tokens/sessions per product capabilities, and reconciles. Earlier Mover certification decisions **must never be used to restore access** for a Leaver identity.

## 26. RBAC Review Implementation Checklist

1. **Scope:** Which apps, tenants, resources, subject kinds, and high-risk roles enter the review?
2. **Source of truth:** Which HRIS/contract/service registry confirms status, manager, sponsor, and effective timestamps?
3. **Identity correlation:** Are stable `identityId` values linked to each target account instead of relying solely on email?
4. **Role catalog:** Do all roles have purposes, owners, permission scopes, risk tiers, versions, and lifecycle states?
5. **Effective access:** Are nested roles/groups, direct grants, local admins, cloud/PAM, and exceptions expanded?
6. **ABAC:** Do attributes bounding tenants, legal entities, resources, and session conditions come from fresh trusted sources?
7. **SoD:** Are static, dynamic, and transaction-level conflicts checked, including inherited and direct access?
8. **Least privilege:** Do roles carry minimal permissions and right scopes; can overly broad roles or standing privileges be split?
9. **Reviewers:** Do certifiers hold proper authority and information, with blocks against self-approval and conflicts of interest?
10. **Campaign:** Are snapshots, cutoffs, deadlines, `KEEP/REVOKE/MODIFY/ESCALATE`, and explainability implemented?
11. **Joiner:** Are baseline rights role-accurate, approved, activated only on start date, and free of duplicate accounts?
12. **Mover:** Are old rights revoked, new roles conflict-free, handover exceptions time-bound, and stale sessions handled?
13. **Leaver/guest:** Are accounts, groups, local rights, API keys/sessions, and expired contracts revoked on the host side?
14. **Service/workload:** Do machine accounts have dedicated owners, environments, scopes, trust rules, and transition/retirement plans?
15. **IdP/SCIM:** Are Group/User mappings, grant sources, PATCH/API support, retries, and effective SaaS access verified?
16. **Stale-state protection:** Are event versions, policy versions, concurrency/idempotency, and rehire generations preventing old-access re-grants?
17. **Reconciliation:** Do all REVOKE/MODIFY decisions include readback and `PARTIAL` handling?
18. **Audit:** Does evidence connect events, policies, reviewers, SoD, connector actions, and actual state without exposing secrets?
19. **Metrics:** Are administrative completion rates separated from real remediation rates, SoD backlogs, and residual access?
20. **Continuous improvement:** Do review findings feed back into role catalogs, provisioning flows, and continuous alerts?

**RBAC review is the mechanism keeping permissions accurate across the identity lifecycle—not a periodic rubber-stamp of group lists.** To cut residual access, organizations must understand effective roles and permissions, enforce owner approvals, verify SoD/least privilege, execute changes across IdP/SCIM/APIs/PAM, and confirm inside applications. Combined with Joiner–Mover–Leaver, ABAC, auditing, and reconciliation, reviews help ensure **the right subject, right access, right resource, right time—and real revocation when no longer needed**.
