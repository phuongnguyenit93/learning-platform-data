# Role-Centric Access Review in IAM Identity Lifecycle Management

## 1. What Is Role-Centric Access Review?

**Role-centric access review** (also called *role-based access review* or *role-centric access certification*) is the activity of **reviewing access rights using the role as the primary organizing unit**. Accountable parties examine **who is assigned a given role**, **what permissions that role carries**, and whether both the assignments and the role configuration remain appropriate for current job duties, security policies, and identity lifecycle states.

In a **Joiner–Mover–Leaver (JML)** **Identity and Access Management (IAM)** system, roles may represent:

- Business roles: `finance_analyst`, `project_manager`.
- Technical application roles: `report_viewer`, `billing_admin`.
- Privileged roles: `production_admin`, `identity_administrator`.
- Workload roles: `report_sync_service`.
- Groups/entitlements mapped to roles across directories, IdPs, or target applications.

For example, for `finance_report_reader`, a role-centric review must answer **who still needs financial report read access**, **whether the role also grants data export or modification**, **which systems actually hold that access**, and **whether retain/revoke outcomes have been executed**.

**Key point:** Role review is not merely sending a user list to a manager to collect “Approve” clicks. It is a disciplined workflow with **scope, evidence, decisions, remediation execution, and effective-access reconciliation**.

### 1.1. Role of Role Review in JML

- **Joiner:** Verifies baseline and job-specific roles were provisioned accurately.
- **Mover:** Catches legacy roles lingering after a department or project transfer.
- **Leaver:** Detects residual accounts or entitlements after a relationship ends.
- **Access governance:** Demonstrates existing rights retain valid owners, justification, and expiration.
- **Audit:** Traces who certified the role, on what basis, and how revocations were verified.

**Periodic review is a detective and corrective control, not a substitute for immediate revocation** when HRIS or an authoritative source emits a Leaver event.

## 2. Why Conduct Role-Centric Reviews?

An enterprise may operate dozens of applications and thousands of entitlements. Reviewing users app-by-app makes it hard for approvers to notice whether a role itself has become **over-assigned** or **accumulated permissions beyond its original purpose**.

Role-centric reviews help:

1. **Verify membership:** Do users still need the role?
2. **Control role design:** Does the role contain only necessary permissions?
3. **Detect privilege creep:** Movers receiving new roles without removing old ones.
4. **Spot sensitive roles:** Privileged accounts or conflicting SoD combinations.
5. **Reduce orphan roles:** Roles lacking owners or valid active holders.
6. **Detect role drift:** SaaS-assigned permissions diverging from the IAM catalog.
7. **Inspect nested groups, hierarchies, and direct grants** that create hard-to-see effective access.
8. **Establish accountability:** Owners see who holds the role and what data is exposed.
9. **Produce audit evidence:** Recorded keep, revoke, modify, or investigate decisions.
10. **Measure remediation outcomes:** Tracking not only decisions, but rights actually removed.

### 2.1. Short Example

User Linh previously worked in Sales and now works in Finance. The system reports Linh holds:

```text
employee_basic
sales_report_exporter
finance_report_reader
```

When reviewing `sales_report_exporter`, the owner sees Linh no longer holds a Sales assignment. The decision is **REVOKE**. IAM must then remove the role across IGA, IdP groups, and/or target apps and verify; if a local role persists, **remediation is incomplete**.

## 3. Unit of Review: Role Holders or Permissions Inside the Role?

“Role review” encompasses two distinct yet connected problems:

| Review Layer | Question | Unit of Decision |
|---|---|---|
| **User–Role Assignment (UA) review** | Who still needs this role? | A user/workload bound to a role and scope |
| **Role–Permission Assignment (PA) review** | Should this role still contain these permissions? | A permission/entitlement bound to a role |
| **Role definition / metadata review** | Is the role still valid with owner, description, scope, and constraints? | Role and configuration version |
| **Role hierarchy review** | Is inheritance across parent/child roles accurate? | Inheritance edges or effective permission set |
| **Effective access review** | What real target permissions does the documented role produce? | Subject–resource–action at target |

**Reviewing only UA** misses scenarios where `report_viewer` was altered to include `report:export`. **Reviewing only PA** misses Linh still holding a Sales role after a Mover event. Complete governance connects both dimensions.

### 3.1. Two Changes with Different Blast Radii

- **Removing UA:** One person loses a role within a scope; check other valid grant sources.
- **Removing PA:** Everyone holding that role may lose a permission simultaneously. This alters **role definition** and requires separate impact analysis, approval, and rollout control.

Never confuse “Revoke user from role” with “Remove permission from role.”

## 4. RBAC Data Model Underlying Role Reviews

A basic RBAC model includes:

- `U`: Set of users/subjects.
- `R`: Set of roles.
- `P`: Set of permissions.
- `UA ⊆ U × R`: User–role assignments.
- `PA ⊆ P × R`: Permission–role assignments.

Example:

```text
UA:
  I-1001 -> finance_report_reader
  I-1002 -> finance_report_reader
  I-1003 -> finance_report_reader

PA:
  finance_report_reader -> report:read

Effective Access:
  user has the role + scope + contextual policy
  -> can read allowed reports
```

In practice, environments also involve **role hierarchies, group mappings, tenant scopes, ABAC conditions, direct grants, token/session caches, and out-of-IGA assignments**.

### 4.1. Never Treat Role Names as Sufficient Evidence

The name `finance_readonly` does not prove a role **lacks export or write permissions**. Reviews must present **permissions and effective rights** drawn from a versioned catalog and/or target systems.

### 4.2. Never Treat Email as Identity ID

Emails, usernames, or DNs can change or be recycled. Bind reviewer decisions to **stable identity IDs, target account IDs, and tenants** to avoid revoking or approving the wrong person.

## 5. Comparing Role-Centric, User-Centric, and Application-Centric Reviews

| Approach | Focus | Best Suited For | Limitations |
|---|---|---|---|
| **Role-centric** | One role and all associated subjects/permissions | High-risk roles or roles with clear owners | May miss direct out-of-role grants |
| **User-centric** | All entitlements of a single identity | Mover/Leaver, manager-led reviews | Managers lack technical role detail |
| **Application-centric** | Who has access inside one system | App owners, local roles, SaaS | Harder to spot cross-app conflicts |
| **Resource-centric** | Who can access specific data/resources | Sensitive data, tenants, projects | Costly to compute full effective access |
| **Privileged access review** | Admin, PAM, JIT, break-glass | High-risk access | Requires sessions/credentials beyond UA |
| **Role-definition review** | Permission sets and role structure | Preventing permission creep | High blast radius when editing PA |

Organizations typically combine approaches. **Role-centric review does not fully replace user-centric or application-centric reviews** when access also arises from local grants, dynamic rules, or standalone keys.

## 6. Which Roles Should Be Prioritized for Review?

Not all roles carry equal risk.

| Role Group | Example | Why Attention Matters |
|---|---|---|
| **Baseline** | `employee_basic` | Broadly assigned; bad mappings affect many people |
| **Business function** | `finance_analyst` | Must match current job duties |
| **Sensitive data** | `payroll_reader` | Reads sensitive HR/compensation data |
| **Data export** | `customer_exporter` | Elevates data exfiltration risk |
| **Approval/transaction** | `invoice_approver` | SoD/fraud risk if mis-assigned |
| **Privileged/admin** | `production_admin` | Can alter configs, accounts, or data |
| **Emergency/break-glass** | `emergency_recovery_admin` | High privilege; requires strict governance |
| **Service/workload** | `ci_deploy_service` | Long-lived secrets/workload roles with low visibility |
| **Legacy/orphan** | `old_project_owner` | May lack owners or active usage |

**Review frequency** should reflect organizational policy, sensitivity, turnover, and audit obligations; no single cadence fits all roles.

## 7. Who Should Review Roles?

Role-centric review requires reviewers who **understand both business rationale and technical permissions**.

| Participant Role | Responsibility |
|---|---|
| **Role owner** | Ensures role definition and holder population are appropriate |
| **Data/resource owner** | Evaluates access to specific resources |
| **Line manager** | Confirms employee’s current duties and need |
| **Application owner** | Confirms entitlement/role mappings inside the app |
| **Security/IGA** | Policy, SoD, privileged reviews, and exceptions |
| **HRIS/VMS/sponsor owner** | Supplies authoritative relationship status |
| **PAM owner** | Checks admin roles, JIT, sessions/credentials |
| **Connector/reconciliation owner** | Executes and verifies remediation |
| **Auditor** | Reads and inspects evidence within authorized scope |

### 7.1. Role Owners May Differ from Managers

A manager knows Linh works on project P1, whereas the **data owner** decides whether Linh may export sensitive datasets. Never assume managers hold authority to certify every technical permission.

### 7.2. Prevent Self-Certification

Holders of admin roles should not be the **sole self-approvers** certifying continued retention of those roles where policy demands independence. Audit delegations and approver groups so the same person cannot request, approve, and execute.

## 8. Overall Architecture of Role Review

```mermaid
flowchart TD
    HR["HRIS / VMS / Sponsor: JML"] --> IGA["IAM / IGA: identity + role catalogue"]
    IDP["IdP / Directory groups"] --> COLLECT["Entitlement collectors"]
    APP["SaaS / On-prem app roles"] --> COLLECT
    PAM["PAM / Vault / JIT"] --> COLLECT
    COLLECT --> SNAP["Review snapshot: UA, PA, scope, effective access"]
    IGA --> SNAP
    SNAP --> ENGINE["Access Review Campaign"]
    OWN["Role / Data / App Owner"] --> ENGINE
    ENGINE --> DEC["KEEP / REVOKE / MODIFY / INVESTIGATE"]
    DEC --> TASK["Remediation tasks / approvals"]
    TASK --> CONN["SCIM / API / Directory / PAM"]
    CONN --> TARGET["Target systems"]
    TARGET --> REC["Readback / Reconciliation"]
    REC --> ENGINE
    ENGINE --> AUD["Audit, evidence, metrics"]
    REC --> AUD
```

One IGA platform may implement multiple boxes in one product; the diagram illustrates **logical roles**, without mandating specific vendors or service counts.

### 8.1. Common Blind Spots

A campaign may display a role from IGA while failing to collect **SaaS local roles**, **nested groups**, or **residual tokens/PATs**. Review conclusions must state **coverage**: which targets were read, which were not, and which permissions could not be verified.

## 9. End-to-End Role Review Workflow

A typical campaign:

1. **Define scope:** Roles, apps, tenants, risk tiers, and review period.
2. **Resolve owners/reviewers:** People who understand the role and hold authority.
3. **Collect observed state:** UA, PA, role hierarchies, group mappings, and local grants.
4. **Capture versioned/timestamped snapshot:** Data and collection method.
5. **Assess risk:** Privileged, SoD, inactive accounts, unused rights, orphaned owners.
6. **Assign items** to reviewers with sufficient decision context.
7. **Make decisions:** Keep, revoke, modify, reassign owner, or investigate.
8. **Finalize approvals** and store evidence; handle conflicts.
9. **Create remediation tasks** for required changes.
10. **Provision/revoke via connectors** per policy and safe ordering.
11. **Readback/reconciliation** to verify actual target access.
12. **Close the review** once items are resolved or governed under exceptions.
13. **Feed lessons back** into role design, JML, and data sources.

### 9.1. Decision State Differs from Execution State

**REVOKE_DECIDED** means the reviewer requested role removal. It **does not equal** `REVOKED_VERIFIED` at the target. Manage these two state layers independently.

## 10. State Machine for a Review Item

```mermaid
stateDiagram-v2
    [*] --> COLLECTED
    COLLECTED --> ASSIGNED: Assign valid reviewer
    ASSIGNED --> IN_REVIEW: Reviewer opens item
    IN_REVIEW --> NEEDS_INFO: Missing context
    NEEDS_INFO --> IN_REVIEW: Data supplemented
    IN_REVIEW --> KEEP_DECIDED: Valid justification to retain
    IN_REVIEW --> REVOKE_DECIDED: No longer needed
    IN_REVIEW --> MODIFY_DECIDED: Scope/role adjustment needed
    IN_REVIEW --> EXCEPTION_REQUESTED: Policy exception needed
    KEEP_DECIDED --> ATTESTED: Verify and lock evidence
    REVOKE_DECIDED --> REMEDIATING: Dispatch revoke task
    MODIFY_DECIDED --> REMEDIATING: Planned revoke/grant
    REMEDIATING --> VERIFYING: Target reports applied
    REMEDIATING --> FAILED: Error or unclear result
    FAILED --> REMEDIATING: Approved retry / fix
    VERIFYING --> VERIFIED: Readback passed
    VERIFYING --> FAILED: Drift / unverified
    EXCEPTION_REQUESTED --> EXCEPTION_APPROVED: Authorized approval, time-bound
    EXCEPTION_REQUESTED --> REVOKE_DECIDED: Not approved
    ATTESTED --> [*]
    VERIFIED --> [*]
    EXCEPTION_APPROVED --> [*]
```

### 10.1. Retaining Does Not Mean Skipping Access Verification

Even for `KEEP`, the system must verify the item represents the **accurate role, scope, and effective permissions**. If data is incomplete or mappings are inaccurate, reviewers should not blind-certify; transition to `NEEDS_INFO` for collector follow-up.

### 10.2. Exceptions Are Not “Closed Forever”

An `EXCEPTION_APPROVED` item requires **rationale, approver, owner, expiration, and compensating controls**. When expired or when JML state changes, the exception must be re-evaluated or revoked.

## 11. Defining Campaign Scope

Review scope must be explicit to avoid gaps or out-of-authority reviews.

Common dimensions:

| Dimension | Example | What to Specify |
|---|---|---|
| Role IDs | `finance_report_reader`, `production_admin` | Stable IDs, not just display names |
| Target systems | `reports-saas`, `accounting-saas` | Presence of local roles |
| Tenant / domain | `tenant-company`, `corp-forest` | Avoid mixing subjects across tenants |
| Environment | production, staging | Different privilege impact |
| Identity type | employee, contractor, guest, workload | Distinct authoritative sources |
| Relationship status | active, suspended, leaver | Status at which point in time |
| Scope | project, dataset, branch | Distinguish resource-scoped access |
| Risk tier | privileged, sensitive-data, baseline | Cadence, reviewers, and evidence |
| Review period | quarterly, event-driven, ad hoc | Snapshot time and decision deadline |

### 11.1. Do Not Review Only Portal-Visible Roles

A role may live in IdP groups, directories, local apps, PAM/JIT, cloud consoles, or service accounts. If a campaign reads only one source, document the **coverage limitation** and compensation plan.

### 11.2. Selecting Roles by Risk

Classification may combine:

- Admin rights or IAM policy editing.
- Sensitive data access.
- Export/execute/payment capabilities.
- Holder count and tenant breadth.
- Shared passwords or standing privileges.
- Difficulty of revocation/observability.
- History of SoD conflicts and drift.
- Mover frequency and active exceptions.

**Risk scores assist prioritization and reviewers**, never serving as proof of valid access.

## 12. Preparing the Role Catalogue Before Review

A reliable role catalogue should describe:

| Field | Meaning |
|---|---|
| `role_id` | Stable identifier |
| `role_name` | Display name |
| `description` | Which business duties the role serves |
| `business_owner` | Accountable owner for business meaning |
| `technical_owner` | Accountable owner for technical mapping |
| `risk_tier` | Risk classification |
| `allowed_identity_types` | Eligible employees, contractors, or workloads |
| `scope_dimensions` | Supported tenants/projects/environments |
| `permissions` | Direct permissions carried by the role |
| `inherited_roles` | Inherited roles, if any |
| `mapping_targets` | Groups/roles in each application |
| `constraints` | SoD, prerequisites, duration, MFA |
| `role_version` | Definition version |
| `review_frequency` | Policy-defined cadence |
| `last_reviewed_at` | Last definition attestation |

### 12.1. Role Owners Differ by Context

A business role may be governed by Finance while mapping across multiple applications; a technical role is managed by an App Owner. Clarify who approves **membership** versus who approves **permission mapping**.

### 12.2. Do Not Review Using Obsolete Role Names

When a role is renamed or migrated, use `role_id` and `role_version` to link prior decisions to the matching definition. If the role’s meaning changed, **do not reuse old approvals** as if permissions stayed identical.

## 13. Collecting Actual Role Assignments

Before presenting lists to reviewers, know **which source and path** granted the role.

Sources may include:

- IAM/IGA assignment catalog.
- Directory/IdP security group memberships.
- Nested groups or dynamic groups.
- SCIM `Groups.members` and `Users.active` state.
- SaaS local roles and direct grants.
- Cloud IAM policies/role bindings.
- PAM privileged eligibility and active grants.
- Vault ACLs, leases, or credential access.
- External tenant guest assignments.
- Service account and workload identity roles.

### 13.1. Timestamped and Sourced Snapshots

Each record should capture:

```text
identity_id = I-1042
role_id = finance_report_reader
scope = tenant-company / finance
source = accounting-saas
assignment_type = DIRECT
observed_at = 2026-11-23T02:00:00Z
source_version = 181
```

**`observed_at` does not equal `effective_at`.** A role observed today may already have lost justification yesterday or have a revocation task in flight.

### 13.2. Never Guess When Collectors Lack Permissions

If a connector lacks permission to read privileged roles in an application, flag **UNOBSERVABLE / COVERAGE_GAP** and open an exception. Do not display an empty list and let reviewers certify “no issues.”

## 14. Snapshots and Handling Mid-Campaign Changes

Campaigns span days. Meanwhile, employees transfer or leave, and SaaS groups/roles change.

### 14.1. Two Types of Data

- **Review snapshot:** Data frozen at campaign open to prove what the reviewer saw.
- **Current authoritative state:** Latest HR, assignment, policy, and entitlement state at decision/execution time.

**Preserve snapshots for audit, yet never use an old snapshot to re-grant access** after business state has changed.

### 14.2. Divergence Example

On 01/11, `sales_reader` belongs to Linh. On 05/11, Linh transfers to Finance. On 08/11, a reviewer opens the campaign and sees the Sales snapshot item.

- Never blindly click `KEEP` based on the old list.
- The system may flag **MOVER_CHANGED / STALE_REVIEW_ITEM**.
- IAM recomputes new rights and creates or verifies the Sales removal task.
- Decisions must reference the snapshot, HR event, and live target state.

### 14.3. Checkpoints and Versioning

Store `snapshot_id`, `captured_at`, `role_version`, `policy_version`, and `source_version`. When an item changes materially, require reviewers to **re-attest** or adjust per policy; do not apply old decisions to newly altered subjects/scopes.

## 15. Reviewing Role Membership Lists (UA Review)

This is the classic role-centric mode: **open a role and review all accounts assigned to it**.

A reviewer should see:

| Field | Example | Why Useful |
|---|---|---|
| Subject | `I-1042` — Linh | Identifies the right person |
| Identity type | employee | Applies employee policy |
| Relationship status | ACTIVE | Eliminates Leaver accounts |
| Org unit / assignment | Finance / P2 | Assesses need |
| Role | `finance_report_reader` | Entitlement under review |
| Resource scope | tenant-company / Finance | Prevents overbroad certification |
| Grant source | HR policy / ticket 774 | Shows justification |
| Original approver | Data Owner | Shows grant history |
| Grant/expiry dates | 01/10 – 31/12 | Detects expired access |
| Last-used signal | Reliable data yes/no | Investigation cue, not auto-decision |
| Effective permissions | `report:read` and inherited rights | Clarifies actual impact |
| SoD risk | None/conflict | Prevents toxic combinations |
| Target readback | VERIFIED/UNKNOWN | Confirms real provisioning |

### 15.1. Reviewers Decide Based on Job Duties

The right question is not “does Linh still work at the company?” but **“does Linh still have valid duties requiring this exact role within this scope for the next period?”**

### 15.2. Unclear Duties

If a reviewer does not understand why a role was assigned, select **INVESTIGATE / NEEDS_INFO** and route to the manager or resource owner. Never force KEEP or REVOKE without information.

## 16. Reviewing Permissions Inside a Role (PA Review)

A role may be held by the right people yet carry unnecessary permissions. **PA review** inspects each permission/entitlement bound to the role.

Example:

| Role | Current Permission | Assessment |
|---|---|---|
| `finance_report_reader` | `report:read` | Appropriate |
| `finance_report_reader` | `report:export` | Data egress risk; needs review |
| `finance_report_reader` | `report:update` | Conflicts with read-only intent |
| `finance_report_reader` | `user:manage` | Anomalous; potential privilege escalation |

Removing `report:update` affects **everyone holding the role**; identify impact, permission owner, target systems, and rollout plan.

### 16.1. Role Definition Changes Need Version Control

Appropriate workflow:

1. Role owner proposes permission set change.
2. Data/Application Owner confirms permission semantics.
3. Security reviews SoD, least privilege, and impact.
4. Run impact analysis on affected users/workloads.
5. Version the role definition/mapping.
6. Deploy via IGA/SCIM/API or policy pipeline.
7. Reconcile **effective permissions** at targets.
8. Record which **role version** the campaign reviewed.

### 16.2. Do Not Edit Only a Catalog Column

If `report:update` is removed from the IAM catalog while the local app retains an `editor` role, actual access has not changed. Verify PA remediation inside affected applications.

## 17. Role Hierarchies, Nested Groups, and Effective Permissions

**Role hierarchies** let senior roles inherit permissions from junior roles. **Nested groups** create indirect group membership chains. Both can combine yet behave differently.

```mermaid
flowchart TB
    ADM["finance_admin"] -->|"Inherits"| APR["finance_approver"]
    APR -->|"Inherits"| READ["finance_reader"]
    ADM --> PERM1["finance:manage_roles"]
    APR --> PERM2["invoice:approve"]
    READ --> PERM3["report:read"]
    U["User I-1042"] -->|"Assigned finance_admin"| ADM
```

Because `finance_admin` inherits both `invoice:approve` and `report:read`, seeing only `finance_admin` **does not imply a single permission**.

### 17.1. Inspecting Grant Paths

An effective permission may stem from:

- Direct role assignment.
- Parent/inherited role.
- Nested directory group.
- Dynamic membership.
- Local application role.
- Direct permission grant.
- Attribute-based ABAC/PBAC rules.
- Issued tokens/sessions carrying claims.

Reviews should show **grant paths** or categorize sources so reviewers do not remove one path while another remains open.

### 17.2. Do Not Remove Access Supported by Another Valid Basis

Someone holds `report:read` via assignments P1 and P2. When P1 ends, remove **the P1 basis**, yet preserve P2 read access within scope if P2 remains valid. Never delete an entire account just because one role source expired.

## 18. SoD: Conflicting Roles and Business Transactions

**Separation of Duties (SoD)** prevents one person from holding combinations enabling unmonitored sensitive workflows.

Example:

| Role A | Role B | Risk |
|---|---|---|
| `invoice_creator` | `invoice_approver` | Creates and approves own payment |
| `vendor_master_editor` | `payment_executor` | Alters beneficiary then disburses funds |
| `access_requester` | `privileged_access_approver` | Requests and approves own privileges |
| `policy_editor` | `policy_deployer` | Modifies and pushes policies to production |

### 18.1. Distinguishing SSD and DSD

- **Static SoD (SSD):** Conflicting roles must not be **assigned** concurrently within scope.
- **Dynamic SoD (DSD):** Multiple roles may be assigned, yet cannot be **activated concurrently** where role activation is enforced.
- **Transaction-level SoD:** Blocks the creator of **a specific transaction** from approving it, regardless of roles.

Evaluate within the exact **app, tenant, project, and transaction scope**; do not assume same-named roles across distinct tenants always conflict or never conflict.

### 18.2. SoD Exceptions Are Not Permanent Grants

Conflicts may hold **approved exceptions** with an owner, compensating controls, and `expires_at`. Reviewers should see the evidence rather than an unsubstantiated `exception=true` flag.

### 18.3. Reviewers Must Not Resolve Conflicts via Arbitrary Deletion

When discovering a conflict, determine **which role is no longer needed** against live data and business processes. Do not delete a critical role blindly if doing so breaks protected workflows; use owner-led remediation.

## 19. Role Risk and Priority-Driven Review Decisions

Roles can carry a `risk_tier` reflecting permission type and blast radius.

### 19.1. Risk Signals

- IAM, directory, cloud, or production admin permissions.
- Reading/exporting sensitive personal data.
- Editing policies or granting roles.
- Creating/approving payments or irreversible actions.
- Holder count and scope breadth.
- Standing vs. JIT/eligible privileges.
- Weak ownership, unclear mappings, stale definitions.
- Active SoD conflicts and exceptions.
- Multi-tenant or external guest reach.
- Unverifiable target entitlements.

### 19.2. Risk Score Is Not the Sole Decision

`last_used_at` aids prioritization yet **does not prove a role is unneeded**: emergency or quarterly roles can be valid despite low usage. Conversely, heavy use does not prove policy compliance.

Combine **business need, approvals, scope, authoritative sources, and effective risk** rather than letting an algorithm auto-KEEP or auto-REVOKE everything.

## 20. Review Decisions and Their Meanings

| Decision | Meaning | Next Action |
|---|---|---|
| **KEEP / CERTIFY** | Role/scope remains needed and valid | Record reason, expiry; check mapping/coverage |
| **REVOKE** | No valid justification for assignment | Create revoke task and verify |
| **MODIFY / REDUCE_SCOPE** | Needs lower role, narrower scope, or shorter TTL | Revoke old, grant new if valid, readback |
| **INVESTIGATE / NEEDS_INFO** | Insufficient data to conclude | Assign owner, deadline, and evidence request |
| **REASSIGN_OWNER** | Role or account lacks accountable owner | Transfer owner, update catalog, re-review |
| **EXCEPTION_REQUESTED** | Special justification outside standard policy | Independent approval, expiry, compensating controls |
| **ROLE_RETIRE** | Role has no remaining purpose | Analyze impacted holders/permissions, migrate, retire |
| **ESCALATE** | Violation, conflict, or overdue | Route to Security/Data Owner/incident |

### 20.1. Never Default to KEEP on Reviewer Silence

**No response** must be resolved by policy. Especially for privileged roles, **overdue items must not auto-recertify**; apply escalation, approved conditional revocation, or compensating controls.

### 20.2. Decisions May Be MODIFY Rather Than Binary KEEP/REVOKE

Someone still needs to read reports without exporting them. Removing the role blocks work; keeping it leaves overprivilege. The right path may be **replacing with a read-only role** after scoped approval and controlled rollout.

## 21. Approvals, Delegation, and Authorized Reviewers

### 21.1. Verifying Reviewer Identity

Never rely solely on display names. Record for each decision:

- Stable reviewer ID.
- Owner type and authority scope.
- Active reviewer status.
- Approval/delegation evidence.
- Timestamp and policy version.
- Relationship to beneficiary/role.
- Decision rationale.

### 21.2. Time-Bound Delegation

When a role owner is away, assign an **authorized delegate** with explicit scope, expiration, and SoD enforcement. Never let requesters pick arbitrary emails to approve sensitive access.

### 21.3. Multi-Tier Reviewers

Technical roles may require:

1. **Manager** confirming ongoing job duties.
2. **Role/Data Owner** confirming the duties require the entitlement.
3. **Security** approving exceptions or special privileges.

Flows may be sequential or parallel per policy. Define **what constitutes sufficient decisions** rather than treating the first person’s “Approved” click as final.

## 22. Evidence for a Review Decision

A decision is audit-ready when it answers:

1. **Who was reviewed?** Which identity and target account?
2. **Which role?** Role ID, version, scope, and permissions?
3. **What data was shown?** Snapshot, sources, observed state.
4. **Who decided?** Reviewer ID, role/delegation, and SoD check.
5. **What was the decision?** KEEP/REVOKE/MODIFY/INVESTIGATE.
6. **Why?** Business justification or policy reason.
7. **When?** Timestamp, effective date, deadline.
8. **Was it executed?** Task IDs and results.
9. **Was it verified?** Target readback, coverage, and verified_at.

### 22.1. Example Review Item JSON

```json
{
  "campaign_id": "REV-2026-Q4-FINANCE",
  "review_item_id": "RI-1042-07",
  "snapshot_id": "SNAP-2026-11-23-01",
  "snapshot_at": "2026-11-23T02:00:00Z",
  "subject": {
    "identity_id": "I-1042",
    "identity_type": "EMPLOYEE",
    "relationship_status": "ACTIVE",
    "department": "FIN"
  },
  "role": {
    "role_id": "finance_report_reader",
    "role_version": "v4",
    "scope": "tenant-company/finance"
  },
  "assignment": {
    "source": "IGA_ROLE_MAPPING",
    "target_system": "reports-saas",
    "target_account_id": "saas-user-1042",
    "observed": true
  },
  "review": {
    "reviewer_id": "I-2201",
    "decision": "KEEP",
    "reason_code": "CURRENT_JOB_REQUIREMENT",
    "decided_at": "2026-11-23T09:00:00Z"
  },
  "remediation_state": "NOT_REQUIRED",
  "policy_version": "ACCESS-REVIEW-V5"
}
```

This is an **illustrative data model**, not a standard API. IDs and timestamps are fictional.

### 22.2. KEEP Decisions Remain Time-Bound

A KEEP outcome neither exempts future cycles nor overrides subsequent JML events. Once a Leaver event takes effect, access must be revoked per authoritative sources **even if a reviewer clicked KEEP the day before**.

## 23. Role-Centric Review in Joiner

For Joiners, role reviews verify **default baseline roles and special initial roles**.

### 23.1. Provisioning Chain

1. HRIS confirms worker ID, relationship, and start date.
2. Identity proofing verifies the subject.
3. IAM creates or links accounts.
4. IGA computes least-privilege roles per assignment.
5. Special roles require separate policy approval.
6. SCIM/API/IdP provisioning grants entitlements.
7. Readback verifies accurate provisioning.
8. Campaign reviews can check **whether baseline roles are overbroad** or onboarding exceptions persist.

### 23.2. Pre-Provisioning

An account may be created before the start date without **activating business roles early** if policy disallows it. Reviews must distinguish **account exists**, **assigned role**, **active role**, and **effective access**.

### 23.3. Duplicate Accounts

If Joiner retries produce two accounts with the same email, reviewing only one account misses the other. Correlate by **stable identity ID, target ID, and tenant**, checking for orphaned/duplicate accounts during reconciliation.

## 24. Role-Centric Review in Mover

Movers are a primary source of **privilege creep**. As responsibilities change, old roles may linger in IGA or target apps.

### 24.1. Sales → Finance Example

```text
Current valid assignments:
  department = FIN
  project = Finance Reporting

Desired roles:
  employee_basic
  finance_report_reader

Observed roles:
  employee_basic
  finance_report_reader
  sales_data_exporter

Role review result:
  sales_data_exporter -> REVOKE
  finance_report_reader -> KEEP
```

Reviewers must see **effective dates**, assignment provenance, and any **active handover exceptions**.

### 24.2. Movers with Multiple Valid Engagements

Someone may participate in P1 and P2 concurrently. Do not assume “changed department” means all prior project roles must disappear. Compute roles across **all active engagements, contracts, and valid exceptions** to avoid false revocations.

### 24.3. Movers Already Remediated Before the Campaign

If a Mover workflow already removed a role before the reviewer decided, mark the item **auto-remediated/superseded** with evidence rather than dispatching redundant revoke/grant commands.

## 25. Role-Centric Review in Leaver

**Leaver** demands immediate action upon authoritative confirmation; role reviews detect **residual accounts/access** rather than delaying action until periodic campaigns.

### 25.1. What to Review

- Persistent IAM/IGA role assignments.
- Directory/IdP group memberships and nested groups.
- SaaS local roles/permissions.
- PAM eligible/active roles and open sessions.
- Vault secret checkouts, personal tokens/PATs/SSH keys.
- Guest access or accounts in external tenants.
- Roles continually re-applied by dynamic group rules.
- Applications lacking readback connectors.

### 25.2. Leaver Review Status

Example:

| System | Role | Action | Outcome |
|---|---|---|---|
| IdP | `finance_report_reader` via group | Remove membership | VERIFIED |
| Accounting SaaS | `invoice_approver` local | Revoke direct role | VERIFIED |
| PAM | `production_admin` eligible | Revoke eligibility + session | VERIFIED |
| Legacy | `old_db_admin` | No verification API | UNVERIFIED |

**Do not mark full offboarding verified if critical roles/credentials remain UNVERIFIED.** Log exceptions, owners, deadlines, and compensating controls.

### 25.3. Leavers with Multiple Contracts

If contract A ends while contract B remains active, identify **which identity/account/role belongs to A**. Do not disable a shared account needed by B; revoke A’s unjustified rights promptly.

## 26. Reviewing Contractors, Guests, and Non-Employee Identities

| Identity Type | Authoritative Source | Review Focus |
|---|---|---|
| Employee | HRIS/HCM | Department, job roles, Mover/Leaver |
| Contractor | VMS, contracts, sponsors | Contract end date, project, sponsor |
| Guest/partner | Sponsors and federation systems | Local roles, tenant, duration, data rights |
| Multiple assignments | Approved business sources | Avoid removing roles justified by another assignment |
| Service account | Service catalog/CMDB | Owner, workload, permissions, credential lifecycle |
| CI/CD workload | Deployment/workload identity platform | Build/deploy rights, environments, secrets |
| Break-glass | Security/PAM governance | Rare use, owner, credential protection, post-use audit |

### 26.1. Do Not Use HRIS Alone to Declare Accounts Orphaned

A service account without a worker ID is **not automatically unauthorized**. It may be governed in a CMDB/service catalog; role reviews must locate business/technical owners and require purpose evidence.

### 26.2. When a Workload Owner Leaves

Never blindly delete production-critical workloads. The proper workflow **revokes the Leaver’s personal access, transfers ownership, evaluates credential rotation, and reviews technical roles**; decommission only upon authorized decision.

## 27. Privileged Roles and PAM/JIT

For `production_admin`, `identity_admin`, or `database_owner`, role reviews must inspect **standing**, **eligible**, and **activated privileges**.

| Concept | Meaning | What to Review |
|---|---|---|
| **Standing role** | Always-active role | Is continuous privilege genuinely needed? |
| **Eligible role** | Can request JIT activation | Request conditions, approvals, MFA, owner |
| **Activated role** | Temporarily elevated privilege | TTL, scope, session, and termination |
| **PAM checkout** | Checked-out credential/session | Recipient, purpose, audit, rotation |
| **Break-glass** | Emergency access path | Governance, alerts, testing, post-use audit |
| **Effective admin access** | Target actually permits admin actions | Credentials, local roles, tokens/sessions, other grants |

### 27.1. Role Review Is Not Just Checking Eligibility

Someone may lose `production_admin` in IGA while keeping an **SSH key, PAT, or open session**. Reconcile target privileges and handle credentials independently of role assignments.

### 27.2. Risk- and Activity-Aware Review

Privileged roles require examining **usage tickets, activation history, duration, SoD, authn assurance, and revocability**. Yet low usage is not automatically wrong: break-glass is designed to stay largely unused. Decisions rely on owners and policy.

### 27.3. Never Auto-Extend Expired Privileges

Expired JIT roles must revoke per policy; never extend them merely because a reviewer has not opened the campaign.

## 28. Directories, IdP, SSO, SCIM, and Role Mapping

A single business role may span multiple layers:

```text
IGA business role:
  finance_report_reader
    |
    +--> Directory / IdP group: grp-finance-report-readers
    |
    +--> SCIM Group: reports-finance-readers
    |
    +--> SaaS application role: report_viewer
    |
    +--> ABAC scope: tenant-company / finance
```

### 28.1. Mappings Must Be Reviewed

A KEEP decision in IGA does not prove:

- The IdP group has accurate members.
- SCIM synchronization finished.
- SaaS lacks separate local roles.
- SSO tokens omit stale claims.
- App-level ABAC still enforces tenant/data bounds.

**Role reviews should combine source mapping checks with target application readback**, especially for sensitive rights.

### 28.2. OIDC/SAML vs. SCIM

- **IdP / OIDC / SAML:** Handles authentication and SSO, optionally emitting group/role claims.
- **SCIM:** Syncs User/Group objects to applications.
- **RBAC/ABAC/PBAC:** Determines effective authorization via roles, attributes, and policies.
- **Target application:** Enforces authorization at the backend.
- **PAM/Vault:** Manages privileged accounts/credentials per capability.

SCIM `PATCH remove member` does not automatically revoke refresh tokens, app sessions, or roles granted directly outside SCIM.

## 29. Remediation: REVOKE Decisions Must Be Executed

Once a reviewer decides to remove a role, the system creates **remediation tasks** per target.

### 29.1. Role Revocation Flow

```mermaid
sequenceDiagram
    autonumber
    participant R as Reviewer
    participant IGA as IAM/IGA
    participant Q as Task Queue
    participant T as Target Application
    participant REC as Reconciliation
    R->>IGA: Decision REVOKE role + scope
    IGA->>IGA: Check current state, grant source, policy
    IGA->>Q: Revoke task (version + idempotency)
    Q->>T: SCIM/API/remove membership
    T-->>Q: Applied or error
    Q->>REC: Request readback
    REC->>T: GET role/group/effective access
    T-->>REC: Observed state
    alt Role absent within scope
        REC-->>IGA: REVOKED_VERIFIED
    else Role remains or unverified
        REC-->>IGA: RETRY_PENDING / UNVERIFIED
    end
    IGA-->>R: Actual remediation outcome
```

### 29.2. Illustrative SCIM PATCH

If a role maps to a SCIM Group, remove a specific user:

```http
PATCH /scim/v2/Groups/group-finance-readers HTTP/1.1
Host: scim.example.org
Authorization: Bearer <redacted-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"target-user-1042\"]"
    }
  ]
}
```

Use only where the provider supports PATCH/Groups and value filters. **Never run `remove path=members` to remove one person**, as it can wipe the whole group.

### 29.3. Never Revoke Access Justified by Another Source

If `finance_report_reader` is granted by **two valid business relationships**, revoking one item must be reconciled. Remove only the **specific grant**, preserving the role if the second source remains valid.

## 30. PA Remediation: Modifying Permissions Inside a Role

If a role should no longer hold `report:export`, execute a **role definition/mapping change**.

Steps:

1. Identify all users/workloads holding the role.
2. Identify impacted systems/resources.
3. Obtain Data/App Owner and Security approval.
4. Check SoD, broken workflows, API configs, and business continuity.
5. Publish a new role version or mapping.
6. Roll out via a controlled deployment strategy.
7. Reconcile effective permissions in apps.
8. Close the PA review once **permissions actually update**.

**Be careful with shared roles:** Changing `employee_basic` permissions can impact the entire enterprise. Never treat “remove permission from role” like a single-user change.

## 31. Desired vs. Observed Access and Completion Evidence

Role reviews examine three views of access:

- **Desired:** Roles/permissions permitted by current sources and policies.
- **Assigned/provisioned:** Roles or groups recorded as granted by IGA/connectors.
- **Observed effective:** Roles/permissions the application actually accepts and enforces.

### 31.1. Post-Review Drift Example

```text
Review decision:
  I-1042 / sales_data_exporter -> REVOKE

IGA state:
  role assignment removed

IdP state:
  grp-sales-exporters membership absent

Target SaaS:
  direct role sales_exporter still present

Result:
  REMEDIATION_PARTIAL
  NOT REVOKED_VERIFIED
```

If the target lacks role readback, record **UNVERIFIED** with an owner and follow-up controls. Never report `COMPLETE` solely on an HTTP 200.

### 31.2. Tokens and Sessions

Issued JWTs may retain old role claims until expiration. Role reviews may mandate session/token handling for sensitive access, yet **removing membership does not automatically rewrite JWTs or kill local sessions**. Audits must document what was actually verified.

## 32. Concurrency, Stale Snapshots, and Outdated Decisions

During a campaign, events may unfold concurrently:

- Linh receives a new role via a valid post-snapshot request.
- Mover/Leaver alters role justification.
- App Owner edits PA mappings.
- Two reviewers act on the same item.
- An old grant task retries after a reviewer chooses REVOKE.

### 32.1. Handling Rules

1. Record `review_item_version` and `snapshot_id`.
2. Before remediation, re-read **identity status and desired state**.
3. Compare role/permission versions against what the reviewer saw.
4. If differences alter access, require **re-evaluation** or mark `SUPERSEDED`.
5. Block stale review events from re-granting access post-Leaver.
6. Use optimistic concurrency for state updates.
7. Preserve immutable histories of all decisions and transitions.
8. Distinguish transient errors, version conflicts, and missing target read access.

### 32.2. Pseudocode Preventing Stale Revoke/Grant

```text
function processReviewRemediation(item):
    currentIdentity = getCurrentAuthoritativeIdentity(item.identityId)
    currentPolicy = getCurrentPolicy()
    currentRole = getRoleDefinition(item.roleId)
    latestGrantSources = getValidGrantSources(item.identityId, item.roleId)

    if item.snapshotRoleVersion != currentRole.version:
        mark(item, REEVALUATION_REQUIRED)
        return

    if item.decision == KEEP:
        if currentIdentity.status in {TERMINATED, SUSPENDED}:
            mark(item, SUPERSEDED_BY_LIFECYCLE)
            return
        storeAttestation(item)
        return

    if item.decision == REVOKE:
        desired = evaluateRoleNeed(currentIdentity, latestGrantSources, currentPolicy)
        if desired == PRESENT:
            requireReviewOfConflictingEvidence(item)
            return

        target = resolveAccountAndTenant(item)
        if target is UNKNOWN:
            mark(item, UNVERIFIED)
            return

        observed = readTargetRole(target, item.roleId)
        if observed == ABSENT:
            mark(item, REVOKED_VERIFIED)
            return

        submitScopedRevokeWithIdempotency(item, target)
        mark(item, VERIFYING)
```

**This is conceptual pseudocode** and does not handle all production race conditions or transactions. For **authoritative Leavers**, prioritize revocation per policy rather than letting un-synced secondary sources accidentally retain expired rights.

## 33. Deadlines, SLAs, and Escalation in Role Reviews

Campaigns require deadlines across stages:

| Milestone | Accountable Role | Risk if Overdue |
|---|---|---|
| **Data collection due** | Connector owner | Reviewers see incomplete lists |
| **Reviewer assignment due** | IGA owner | Items lack accountable certifiers |
| **Review decision due** | Role/Data Owner | Existing access goes uncertified |
| **Exception approval due** | Security/Owner | Indefinite exceptions |
| **Remediation due** | Target/Connector owner | Marked-for-removal roles stay active |
| **Verification due** | Reconciliation owner | Unclear whether access actually ceased |
| **Campaign closure due** | Campaign owner | Incomplete final reporting |

### 33.1. Overdue Does Not Become KEEP

If a reviewer fails to respond, apply policy actions such as escalated review, temporary suspension of special privileges, or **approved** compensating controls. Never use “silence = approved” as the default for high-risk roles.

### 33.2. Leaver SLAs Differ from Review Cadences

Departed employees’ access must be revoked via **immediate offboarding upon effective date**, not held until quarterly campaigns close. Leaver items appearing in a campaign represent **drift findings**, not permission to keep access active.

## 34. Auditing and Audit Evidence

At minimum, audits must answer **who reviewed which role, what data they saw, what they decided, and whether target access changed**.

| Field | Purpose |
|---|---|
| `campaign_id` / `review_item_id` | Traces campaign and decision row |
| `snapshot_id` / `captured_at` | Data presented to reviewer |
| `identity_id` / `target_account_id` | Identifies exact subject |
| `role_id` / `role_version` | Identifies exact role definition |
| `scope` / `tenant_id` | Access boundaries |
| `reviewer_id` / `delegation_ref` | Authorized decision-maker |
| `decision` / `reason_code` | KEEP/REVOKE/MODIFY and justification |
| `policy_version` / `sod_result` | Applied rules |
| `decided_at` / `effective_at` | Timestamps |
| `task_id` / `connector_operation_id` | Execution tracking |
| `observed_state` / `verified_at` | Readback evidence |
| `exception_owner` / `deadline` | Unresolved cases |

### 34.1. Remediation Audit Example

```json
{
  "campaign_id": "REV-2026-Q4-FINANCE",
  "review_item_id": "RI-1042-08",
  "identity_id": "I-1042",
  "role_id": "sales_data_exporter",
  "role_version": "v2",
  "scope": "tenant-company/sales",
  "reviewer_id": "I-2201",
  "decision": "REVOKE",
  "reason_code": "MOVER_ROLE_NO_LONGER_NEEDED",
  "decided_at": "2026-11-23T09:15:00Z",
  "remediation_task_id": "TASK-RV-778",
  "target_system": "reports-saas",
  "target_account_id": "saas-user-1042",
  "remediation_state": "REVOKED_VERIFIED",
  "observed_role_present": false,
  "verified_at": "2026-11-23T09:19:00Z"
}
```

This is fictional data. **Never store passwords, bearer tokens, session cookies, private keys, or unnecessary HR data in audit records.**

## 35. Metrics for Measuring Role Review Effectiveness

| KPI | Interpretation |
|---|---|
| **Review coverage** | Share of in-scope roles/assignments collected and routed |
| **Certification completion rate** | Share of items with valid decisions |
| **Remediation verified rate** | Share of REVOKE/MODIFY items passing readback |
| **Unverified revocation count** | Revocations requested without verification proof |
| **Privileged role review coverage** | Coverage of privileged roles |
| **Role owner coverage** | Share of roles with valid owners |
| **Permission mapping drift** | Roles whose live permissions diverge from catalog |
| **Mover leftover-role count** | Old roles lingering after duty changes |
| **Leaver residual role age** | Duration roles persisted post-Leaver |
| **SoD conflict rate** | Count/share of conflicting role combinations |
| **Overdue review items** | Undecided items past deadline |
| **Review decision quality** | Items reversed due to missing context |
| **Orphan role count** | Roles lacking owner, purpose, or holders |
| **Role definition change impact** | Subjects/resources affected by PA updates |

### 35.1. Do Not Optimize for KEEP Counts

A campaign with 100% `KEEP` does not prove strong governance; it may indicate **rubber-stamping**. Inspect data completeness, justification quality, SoD/privileged coverage, and remediation results.

### 35.2. Period-over-Period Comparisons

Tracking trends in unnecessary roles, revocation latency, and orphan accounts is more meaningful than counting approved tickets. Reports must explain scope changes across periods.

## 36. End-to-End Example: Reviewing Financial Roles

Suppose an enterprise runs HRIS, IGA, IdP, an accounting SaaS, a SCIM connector, and a PAM tool.

`finance_report_reader` grants `report:read`. `sales_data_exporter` permits exporting Sales data. `invoice_approver` approves invoices subject to SoD.

### 36.1. Campaign Creation

IGA starts `REV-2026-Q4`, collecting:

- Identities and assignments from HRIS.
- IGA-assigned roles.
- Directory/IdP groups.
- SaaS local roles and SCIM memberships.
- SoD and privileged grants.
- Role permission mappings and owners.

### 36.2. Finding Stale Roles Post-Mover

Linh transferred from Sales to Finance. The snapshot shows Linh holds both `sales_data_exporter` and `finance_report_reader`.

The role owner verifies Linh has no Sales duties and decides:

```text
I-1042 / sales_data_exporter -> REVOKE
I-1042 / finance_report_reader -> KEEP
```

IAM removes the Sales role across targets; one local SaaS still holds the grant, leaving `REVOKE` unverified and generating a follow-up task.

### 36.3. Detecting Role Permission Creep

The Data Owner discovers `finance_report_reader` was modified previously to include `report:export`. They decide to remove export from the role to enforce read-only design.

This is **PA remediation**, affecting all holders. Before rollout, run impact analysis, verify legitimate exporters have a dedicated role, and confirm the app blocks export under read-only rights.

### 36.4. Detecting SoD

Another employee holds both `invoice_creator` and `invoice_approver` in the same scope. Review flags the SoD conflict; the Finance Controller checks duties, proposes removing the unneeded role, and verifies **transaction-level SoD** in the app.

### 36.5. Mid-Campaign Leaver

An employee leaves while their review item is still open. Offboarding must **revoke access immediately**, without waiting for the reviewer. The item transitions to superseded/auto-remediated with event links and evidence, preventing a late KEEP from re-granting access.

### 36.6. Closing the Campaign

The campaign concludes fully only when:

- Decisions are recorded by valid reviewers.
- Required PA/UA remediations are executed.
- Reconciliation verifies target access within scope.
- Unverified items carry clear owners, deadlines, and exceptions.
- Summary reporting covers coverage, SoD, privileged roles, and residual access.

**Lesson:** Role-centric review must concurrently verify **who holds the role** and **what permissions the role holds**, then confirm **effective access on target systems**.

## 37. Essential Test Cases

| Scenario | Expected Outcome |
|---|---|
| Role lacks owner | No auto-approve; assign owner/escalate |
| Role displays wrong permission set | Block review or enrich data |
| Active user lacks related assignment | Propose REVOKE with evidence |
| User holds two valid assignments | Do not remove role backed by remaining valid basis |
| Leaver appears in snapshot | Revoke immediately via JML; do not wait for campaign |
| Item KEPT then user becomes Leaver | KEEP never blocks offboarding |
| Manager self-approves own admin role | Blocked per SoD/approval policy |
| Delegated reviewer’s delegation expired | Attestation rejected |
| Reviewer lacks sufficient context | NEEDS_INFO; never force KEEP |
| Unused role is break-glass | Check governance; do not delete arbitrarily |
| PA changed `report_viewer` to add export | Caught by impact/permission review |
| Removing PA from shared role | Change management and impact testing |
| Role hierarchy inherits admin permissions | Effective permissions surfaced |
| Nested group still grants role after direct removal | Detected by reconciliation |
| Dynamic group re-adds member | Fix rule/source attribute |
| SCIM PATCH 2xx yet local role persists | Do not mark REVOKED_VERIFIED |
| SaaS lacks readback | UNVERIFIED with owner/exception |
| Issued token retains old role | Do not assume all sessions revoked |
| Same-named roles in different tenants | Never merge roles |
| Email changes between snapshot and decision | Stable ID preserves link |
| Reviewer narrows item scope | Re-evaluate approval and version |
| Two reviewers act concurrently | Optimistic concurrency prevents overwrite |
| Role definition version shifts mid-flight | Require re-evaluation |
| Old role-grant job retries after Leaver | SUPERSEDED; no re-grant |
| Revoking role of workload lacking HR record | Check CMDB/owner |
| Service account owner becomes Leaver | Hand over owner, review credentials; no blind deletion |
| JIT privileged role expires | Revoke activation/session per policy |
| Exception `expires_at` passed | Revoke or re-approve |
| Reviewer silent past deadline | Escalate; never default KEEP |
| Audit log contains tokens/passwords | Redact and treat as security defect |
| Campaign closes with critical UNVERIFIED items | Never claim fully verified |
| Role granted via out-of-IGA direct grant | Caught by collector/app review |
| Deleted from IGA yet guest account remains | Tracked via cross-tenant coverage |
| One source revoked while another valid source exists | Preserve valid justified access |
| PA catalog updated yet target mapping unchanged | Remediation unverified |

## 38. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Sending raw user–role lists to managers | Nobody understands technical permissions | Provide role descriptions and effective permissions |
| Reviewing UA only, ignoring PA | Role permission creep goes unnoticed | Dedicated role-definition review |
| Reviewing only IGA roles | Misses local/direct grants | Collect from targets and reconcile |
| Using email as sole ID | Mis-linking; email changes break tracking | Stable identity/target IDs |
| Missing role owners | Stalled items or unaccountable sign-offs | Owner assignment and escalation |
| Self-certifying admin roles | SoD violation | Independent approval |
| Auto-KEEP when overdue | Dangerous access lingers | Policy-driven escalation |
| Removing role permissions without impact analysis | Mass workflow outages | PA change governance |
| Removing shared role when one assignment expires | Valid concurrent access cut | Inspect all grant sources |
| Trusting “read-only” role names | Hidden export/write rights missed | Effective permissions/mappings |
| Ignoring nested groups/hierarchies | Access persists post-revoke | Grant-path analysis |
| Storing only REVOKE decisions | Unknown whether target changed | Remediation tasks + verification |
| Treating HTTP 200 as total revocation | Tokens, sessions, local roles survive | Target readback and session controls |
| Replacing Leaver handling with periodic review | Weeks of residual access | Immediate JML enforcement |
| Using stale snapshots to re-grant roles | Stale grants post-Mover/Leaver | Version/current-state checks |
| Skipping service accounts | Privileged workloads unchecked | Service catalog/CMDB and ownership |
| Deleting bots when owner leaves | Production outages | Ownership transfer and rotation |
| Reporting 100% coverage despite collector failure | Misleading reporting | Coverage gaps and exceptions |
| No follow-up cycle after role review | Privilege re-accumulates | Risk-based cadence and event-driven review |

## 39. Role-Centric Review Implementation Checklist

Before launching a campaign, the IAM team should verify:

- **Role scope:** Roles, tenants, applications, environments, and identity types listed?
- **Ownership:** Role owners, data owners, app owners, and delegates valid?
- **Catalogue:** Role IDs, permission sets, hierarchies, mappings, risks, and versions clear?
- **Coverage:** UA, PA, direct grants, SCIM/groups, and privileged roles collected?
- **Snapshot:** Timestamp, sources, versions, and stale-data detection in place?
- **JML:** Joiner, Mover, Leaver, rehire, and concurrent contracts handled properly?
- **SoD:** Role conflicts and transaction-level rules evaluated?
- **Review UX:** Reviewers clearly see person, role, effective permissions, scope, and rationale?
- **Decisions:** KEEP/REVOKE/MODIFY/INVESTIGATE/EXCEPTION semantics defined?
- **Approvals:** Self-approval, expired delegations, and auto-KEEP blocked?
- **Remediation:** Target-specific tasks, idempotency, retries, and owners?
- **Verification:** Readback of actual access distinguishing VERIFIED/UNVERIFIED?
- **Sessions:** Scope to handle IdP tokens, SaaS sessions, and PAM leases when needed?
- **Audit:** Who decided, what data was shown, when, and what resulted?
- **Metrics:** Coverage, SoD, stale roles, remediation lag, and residual access tracked?

Tailor the checklist to organizational policies and each application’s observability; **no single review method catches every entitlement**.

## 40. Core Principles to Remember

**Role-centric access review confirms that roles are held by the right people, for the right duties, and carry the right permissions.** It is a vital IAM governance layer, trustworthy only when backed by accurate data, sound decisions, and verified enforcement.

Core principles:

1. **Separate UA and PA:** Verify both **who holds the role** and **what permissions the role holds**.
2. **Review effective access, not role names:** Account for hierarchies, groups, direct grants, and ABAC scopes.
3. **Assign proper reviewers:** Managers know job need; role/data/app owners know permissions; Security handles SoD/privileges.
4. **Prevent self-approval of privileges:** Control delegations and self-certification.
5. **Use sourced, versioned data:** Snapshots for audit, current state for decisions/execution.
6. **SoD and risk-based prioritization:** Focus on admin, sensitive data, export, and ownerless accounts.
7. **Never auto-KEEP on silence:** Escalate or apply policy actions.
8. **Govern role definition edits:** A PA change impacts everyone holding the role.
9. **Integrate with JML:** Joiner gets least privilege; Mover removes old rights; Leaver revokes immediately without waiting for campaigns.
10. **Cover workloads too:** Service accounts, guests, contractors, and PAM/JIT have distinct sources and lifecycles.
11. **Remediation requires readback:** REVOKE decision does not equal REVOKED_VERIFIED.
12. **Reconcile target access:** SCIM/IdP/SSO/RBAC/ABAC cover different layers; tokens and sessions can linger.
13. **Prevent stale grants:** Never replay grant tasks after relationships/policies change.
14. **Maintain full audits:** Reviewer, rationale, role/version, target, state, and execution proof.
15. **Measure residual access:** Prioritize verified revocations, true coverage, and remediation time over KEEP button counts.

**Conclusion:** Role-centric access review gives organizations **a business-responsibility view of access**, catching users holding obsolete roles or roles accumulating dangerous permissions. When integrated with **HRIS, Joiner–Mover–Leaver, IdP, SSO, SCIM, RBAC/ABAC, PAM, auditing, and reconciliation**, review decisions translate into **verified real-world revocations**, cutting **residual access** across the enterprise.
