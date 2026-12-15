# Improving Access Recertification in IAM Identity Lifecycle Management

## 1. What Is Improving Recertification?

**Improving access recertification** is the process of measuring, refining, and elevating the quality of an **access recertification** program so that decisions to *retain, revoke, or modify access* reflect genuine business need and are truly enforced at target systems.

A typical recertification program asks managers, data owners, or application owners to periodically confirm whether users still need their **roles, groups, and entitlements**. However, simply mailing out spreadsheets of thousands of rows and asking people to click `Approve` can produce high completion rates while **retaining substantial residual access**.

Improving recertification is therefore not simply “cutting approval time.” The objective is increasing **accuracy, explainability, verified remediation rate, and risk-aligned coverage** while reducing unnecessary manual clicks.

Within the **Identity and Access Management (IAM)** module, this topic connects directly to the **Joiner–Mover–Leaver (JML)** lifecycle: access provisioned at join, adjusted on role transfer, and revoked upon termination. Recertification acts as a supplemental control layer detecting **lingering discrepancies** across HRIS, IdP, SSO, SCIM, RBAC/ABAC, SaaS applications, and service accounts.

### 1.1. Illustrative Example

Last quarter, 90% of review requests were answered before deadline. Yet 40 `REVOKE` decisions were never executed by the SCIM connector, 12 Leaver accounts still held local roles, and many reviewers could not see actual permissions inside roles.

A well-directed improvement effort will:

1. Clarify what data reviewers see and which actions those rights permit.
2. Separate **review decisions** from **revocation outcomes**.
3. Focus on sensitive roles and unjustified post-Mover/Leaver access.
4. Create owned, SLA-bound revocation tasks with post-execution **readback**.
5. Measure whether actual residual access decreases.

**Principle:** *Campaign closed* does not mean *access verified*, and *reviewed* does not mean *risk reduced*.

## 2. Distinguishing Access Review, Recertification, and Continuous Improvement

| Concept | Question | Primary Outcome |
|---|---|---|
| **Access review** | Who holds what access and what looks anomalous? | Inspection lists, access analysis |
| **Access recertification** | Who holds authority to confirm that access remains valid? | KEEP/REVOKE/MODIFY decisions and evidence |
| **Remediation** | Have access-change decisions been enforced? | Grant/revoke tasks, role/scope changes |
| **Reconciliation** | Does actual target access match permitted access? | Verification, drift, and exceptions |
| **Continuous improvement** | Is the review system cutting risk and effort? | Metrics, root-cause analysis, process fixes |

Not every system uses identical status names. What is mandatory is **separating intent, decision, technical action, and effective access**.

### 2.1. Improvement Does Not Replace Lifecycle Events

- A verified **Leaver** must not retain access merely because the recertification campaign has not arrived.
- A **Mover** must have desired access recomputed upon transfer rather than waiting for next quarter's reviewer to remove old roles.
- A **Joiner** requires least-privilege baseline provisioning per policy; recertification catches over-provisioning errors.
- A **workload** lacking an HRIS profile must be reviewed via service catalog/CMDB and its proper owner.

Recertification audits **lifecycle and authorization quality**, rather than serving as the sole engine driving the lifecycle.

## 3. Common Issues Making Recertification Ineffective

| Symptom | Possible Cause | Risk |
|---|---|---|
| Reviewers KEEP nearly 100% | Do not understand roles, too many items, lack time | Rubber-stamping, keeping unneeded rights |
| High completion yet high residual access | Measuring approvals only, not remediation | False sense of security in reports |
| Reviewers see cryptic technical codes | Missing business context, owner, and permission mapping | Unjustified decisions |
| One person must review thousands of items | Poor reviewer routing, overly broad scope | Fatigue, bulk clicking without analysis |
| Leaver access keeps appearing | Slow HR/connector sync or skipped apps | Accounts remain active post-offboarding |
| Local SaaS roles excluded from campaigns | Reading only IGA/IdP | Artificial coverage |
| Revoked access reappears | Dynamic groups, old rules, stale event retries | Unintended re-provisioning |
| Ownerless service accounts | Relying solely on HRIS for identities | Uncertified privileged workloads |
| SoD conflicts still approved | Conflicts or exceptions hidden from reviewers | One person can execute end-to-end sensitive flows |
| Repeated overdue campaigns | Unclear SLAs, owners, escalations | Uncertified access persists |

Effective improvement requires **measuring before changing** and categorizing causes. Never automatically assume every KEEP is wrong; baseline roles or emergency rights can have valid grounds despite infrequent usage.

## 4. Setting Measurable Improvement Goals

Goals should reflect **security, auditability, and operational cost**.

| Dimension | Meaningful Goal | Illustrative Metric |
|---|---|---|
| **Coverage** | Observe critical privileges across all sources | % of targets/entitlements with readback |
| **Decision quality** | Reviewers decide from accurate data | % of items with owner, scope, and justification |
| **Remediation** | Access marked for removal is truly removed | % of REVOKEs verified at target |
| **Timeliness** | Residual access resolved quickly | Median/P95 revoke-to-verify latency |
| **Risk reduction** | Shrink exposure of sensitive roles | Count of unjustified privileged assignments |
| **Reviewer effort** | Cut low-value manual effort | Review time per item with adequate context |
| **Data trust** | Cut unmapped people/targets | % of orphan/unmapped accounts |
| **Auditability** | Traceable evidence | % of items with complete reviewer + policy + evidence |
| **Governance** | Right people, SoD, and exceptions | Unresolved self-approvals/conflicts |
| **Sustainability** | Fewer recurring old bugs next cycle | Repeat finding rate across cycles |

**Never aim to push the REVOKE rate near zero.** High revocation rates may reflect healthy cleanup—or poorly running provisioning/lifecycle controls. Always analyze alongside sources and trends.

### 4.1. Baselines Require Timestamp and Scope

For example, a baseline states: “Privileged roles across 8 production apps, captured Nov 1, 1,200 review items, 90% target readback capability.” If the next cycle covers 30 apps, do not compare aggregate rates **without normalizing scope**.

## 5. PDCA Improvement Cycle for Recertification

A practical method is **Plan–Do–Check–Act (PDCA)**.

```mermaid
flowchart LR
    P["PLAN: baseline, risk, root cause, goals"] --> D["DO: pilot, fix UX/automation/connectors"]
    D --> C["CHECK: coverage, decision quality, verified revokes"]
    C --> A["ACT: standardize, update policy, expand rollout"]
    A --> P
```

- **Plan:** identify top failures, data sources, owners, and success thresholds.
- **Do:** pilot on a bounded role/app set instead of flipping enterprise-wide overnight.
- **Check:** compare before/after metrics, measuring both operational errors and residual access.
- **Act:** keep effective changes, fix shortfalls, and update runbooks and policies.

### 5.1. Never Optimize Just One Link

Speeding up approvals while connectors keep failing **does not reduce risk**. Increasing auto-revocations while account mapping is wrong causes **revoking the wrong people**. Improvements must balance the end-to-end chain: **data → decision → remediation → verification**.

## 6. Maturity Model for Recertification Programs

A reference maturity scale:

| Level | Characteristics | Next Upgrade Target |
|---|---|---|
| **M1 — Manual** | Spreadsheets/emails, inconsistent privileges | Stable IDs, owners, event logs |
| **M2 — Workflow-driven** | Campaigns, approvals, and statuses | Standardized roles/entitlements, SLAs |
| **M3 — Reconciled** | Connectors, verified revocation, drift detection | Effective access data and risk prioritization |
| **M4 — Risk-aware** | Role risk tiers, JML triggers, reviewer context, SoD | Adaptive cadence, controlled automation |
| **M5 — Continuous governance** | Change monitoring, revalidation, impact metrics, role-design feedback | Continuous testing, cutting drift sources |

This is a **self-constructed learning model**, not an official certification standard. An enterprise may sit at M4 on critical apps yet M2 on legacy systems; never use one single maturity label to mask disparities.

### 6.1. Prioritize Maturity Upgrades by Risk

Improve high-impact privileges first: IAM admins, production, sensitive data exports, payment approvals, and external accounts. Only after mastering **evidence and remediation** should automation expand to routine roles.

## 7. Improvement Architecture: From Identity to Effective Access

```mermaid
flowchart TD
    HR["HRIS/VMS: JML, assignments"] --> DATA["Identity & relationship graph"]
    SVC["Service catalog/CMDB: workloads"] --> DATA
    IDP["IdP/Directory/SSO groups"] --> COL["Collectors: target accounts, groups, roles"]
    APP["SaaS/On-prem/Cloud APIs"] --> COL
    PAM["PAM/Vault/JIT"] --> COL
    DATA --> MATCH["Identity-account correlation"]
    COL --> MATCH
    MATCH --> GRAPH["Effective access graph + provenance"]
    CATALOG["Role catalog / RBAC/ABAC/PBAC / SoD"] --> GRAPH
    GRAPH --> RISK["Risk tier / recertification trigger"]
    RISK --> CAMP["Campaign + reviewer workspace"]
    CAMP --> DEC["KEEP / REVOKE / MODIFY / INVESTIGATE"]
    DEC --> REM["Remediation orchestration"]
    REM --> TARGET["SCIM/API/PAM/Target"]
    TARGET --> VER["Readback / reconciliation"]
    VER --> METRIC["Metrics, audit, improvement backlog"]
    METRIC --> CATALOG
    METRIC --> DATA
    METRIC --> RISK
```

This **logical architecture** does not require every piece to live inside one IGA product. It stresses that good recertification decisions depend on **source data, effective access, ownership, and verifiability**.

## 8. First Improvement Step: Identity Data Quality

Reviewing the right permissions on the wrong person is worse than not reviewing. Build a solid **identity–account correlation** foundation.

### 8.1. Data to Reconcile

| Data Type | Key Fields | Sources to Check |
|---|---|---|
| Employees | `identity_id`, `worker_id`, status, effective date | HRIS/HCM |
| Contractors | Contract, sponsor, end date, assignment | VMS/sponsor |
| Guests | External principal, tenant, sponsor, expiry | Federation/app owner |
| Workloads | `workload_id`, environment, owner, purpose | Service catalog/CMDB |
| Target accounts | `target_account_id`, tenant, active, type | SCIM/API/directory |
| Entitlements | Role/group/permission ID, scope, source | IGA + target |
| Sessions/credentials | Token/lease/session reference and status | IdP, PAM, app if available |

### 8.2. Errors to Detect

- Two app accounts mapping to the same email yet belonging to different people/tenants.
- Email changes causing grants to bind to the wrong party.
- Guest accounts with expired sponsors.
- Workloads using credentials of departed staff.
- Local accounts unmapped to an identity.
- HRIS showing `TERMINATED` while the app remains `active=true`.

**Never use email as the sole identifying key**; use stable IDs and evidenced mappings.

### 8.3. Unverifiable Status

An unowned account should hold status `UNMAPPED / NEEDS_INVESTIGATION`, rather than auto-KEEP or auto-DELETE merely because no HR record was found.

## 9. Measure Effective Access, Not Just Assigned Roles

A catalog role may list one set of permissions, yet actual in-app access is shaped by:

- Role hierarchies and nested groups.
- Dynamic group memberships.
- Direct grants at SaaS or cloud.
- ABAC/PBAC scopes by tenant, project, device, and time.
- Access tokens/refresh tokens or sessions issued prior to removal.
- PAM eligible and activated privileges.
- API keys/PATs/SSH keys independent of IdP.
- Roles in external tenant/guest contexts.

### 9.1. Improving With Grant Provenance

Store the **grant path** for every effective entitlement:

```text
identity I-1042
  -> department=FIN (HRIS, version 44)
  -> business_role=finance_reader
  -> IdP group=grp-finance-readers
  -> SCIM group=reports-finance
  -> SaaS app_role=report_viewer
  -> effective action=report:read, scope=tenant-company/finance
```

Reviewers understand **why the person holds the access**. On REVOKE, orchestration knows **which source to modify** instead of deleting one dashboard row.

### 9.2. Verifying Data Visibility

A collector reading `Groups` without reading `local_roles` cannot claim “complete app privileges.” Record `coverage_level` and put missing connectors/manual checks in the backlog.

## 10. Improving Scope With a Risk-Based Approach

Rather than sending an identical checklist for every user/role, prioritize by **sensitivity and likelihood of erroneous access**.

Useful signals:

| Signal | Example | Impact on Review Plan |
|---|---|---|
| High privilege | `identity_admin`, `production_admin` | Independent owner, check JIT/PAM |
| Sensitive data | Payroll, customer exports | Data owner review, clear scope/resources |
| SoD conflict | Create and approve invoices | Early review, forbid auto-KEEP |
| Recent Mover | Changed department/project | Check old and new roles |
| Leaver or contract end | User status terminated | Immediate lifecycle revocation |
| Ownerless | Orphan account/role | Investigation, never auto-certify |
| Long unused | Reliable usage telemetry | Suggest inspection, never blind auto-revoke |
| Direct grants outside IAM | Local SaaS role | Remediation and governance |
| Multi-tenant | External guest, cross-tenant scope | Rigorous owner/scope review |
| Incomplete data | Connector lacks readback | Raise priority for gathering evidence |

### 10.1. Scoring Does Not Replace Policy

Some organizations compute priority scores, though **no standard formula fits every system**. Example:

```text
priority_score =
    severity_weight
    + privileged_role_weight
    + sod_conflict_weight
    + stale_relationship_weight
    + missing_owner_weight
    + direct_grant_weight

priority_score only determines REVIEW PRIORITY;
it does not automatically imply PERMIT or REVOKE.
```

Calibrate for context, avoid **mis-prioritizing due to missing data**, and keep audited overrides for special risks.

## 11. Moving from Bulk Campaigns to Event-Driven Reviews

Quarterly/annual **periodic recertification** can miss mid-cycle shifts. One improvement is **event-driven recertification**: creating or refreshing review items whenever events alter the basis of access.

### 11.1. Useful Triggers

- Mover changing department, manager, project, branch, or tenant.
- Contractor extension or expiry.
- Role expanding from read-only to export/admin.
- User receiving a new privileged role.
- Detection of an SoD conflict.
- Appearance of a direct grant outside the catalog.
- Role or app changing owner.
- Resource changing data classification.
- Credential/service owner changing.
- Exception-granted privilege nearing expiry.
- Reconciliation detecting an unexpected entitlement.

### 11.2. Event-Driven Does Not Wait for Reviewers to Revoke Leavers

For Leavers, the system must **execute revocation upon authoritative event**, generating evidence/exception reviews as needed. Never open an approval-waiting request letting a departed person keep using access.

### 11.3. Combining Periodic and Event-Driven Reviews

```mermaid
flowchart LR
    PERIOD["Periodic schedule: risk-based review"] --> GEN["Generate scoped review items"]
    EVENT["Mover / Role change / SoD / Drift"] --> GEN
    GEN --> CHECK{"Duplicate or superseded task?"}
    CHECK -->|Yes| MERGE["Link/re-evaluate, avoid duplicate work"]
    CHECK -->|No| ASSIGN["Assign authorized reviewer"]
    MERGE --> ASSIGN
    ASSIGN --> DEC["Decision + evidence"]
    DEC --> VERIFY["Remediation + readback"]
```

Event-driven reviews succeed only when **event ordering, deduplication, identity matching, and current-state checks** are reliable.

## 12. Adapting Review Cadence to Risk

One approach builds **review cadence** around role risk tiers and events instead of applying one uniform cycle to all roles.

| Access Type | Way to Think About Frequency | Priority Evidence |
|---|---|---|
| Low-risk baseline roles | Periodic campaigns + automated data checks | Relationship status, owner |
| Sensitive data access | More frequent reviews per policy | Data owner, scope, usage rationale |
| Privileged standing roles | Priority monitoring and recertification | PAM, MFA, SoD, usage, and JIT eligibility |
| Guests/contractors | Triggered by sponsor/contract end | Relationship term, tenant, local roles |
| Workload/service roles | When owner/scope/deployment changes + periodic | Service catalog, credentials/roles |
| Break-glass | Dedicated governance and drills/inspections | Owner, incident usage, recovery controls |

**Do not turn numbers like 30/90 days into mandatory standards** without organizational policy and applicable legal requirements. Cadence should reflect risk, churn, and review cost.

## 13. Optimizing Reviewer Assignment

The right reviewer must **know why access is needed for work** and **hold authority to decide**.

| Decision Type | Potential Accountable Party |
|---|---|
| Business need | Line manager/sponsor |
| Data access | Data/resource owner |
| Technical roles/permissions | Application/role owner |
| SoD/privileged exceptions | Appropriate Security, Finance Controller, or PAM owner |
| Workload/service grants | Service owner + technical owner |
| Guests and external tenants | Sponsor + tenant/resource owner |

### 13.1. Preventing Self-Approval

Never assign admin A's `production_admin` item to A when policy requires an independent certifier. Verify **`identityId`** post-delegation, not just UI name/email.

### 13.2. Avoiding Reviewers Unfamiliar With Technical Roles

A manager knows an employee needs reporting yet does not recognize `APP_FIN_004`. Improvement means showing **business descriptions, effective permissions, scope, and owners**, or adding a role-owner review layer rather than forcing managers to blind-click KEEP.

### 13.3. Tracking Reviewer Workload

An owner receiving thousands of items needs **grouping by role/risk, search, sort, grant reasons, controlled bulk decisions**, and realistic SLAs. Never speed things up by defaulting everything to KEEP.

## 14. Improving Reviewer UX With Useful Context

A quality review item should immediately answer:

1. **Who has access?** Identity ID, properly scoped display name, identity type.
2. **Which access?** Role ID, permission set, resource/actions, scope.
3. **Where from?** HR policy, access request, group, direct grant, or admin.
4. **Why granted?** Duties, prior ticket, and approval.
5. **Until when?** Effective date, expiration, exception TTL.
6. **Any changes?** Mover/Leaver or updated policy mapping.
7. **What risk?** Privileged, SoD, data classification, cross-tenant.
8. **Actually active?** Target readback, sessions/credentials where relevant.
9. **Impact if removed?** Legitimate tasks depending on the role.
10. **Who owns it if questions arise?** Role/data/technical owner.

### 14.1. Poor UI vs. Supportive UI

| Context-Poor UI | Decision-Supporting UI |
|---|---|
| `APP_FIN_004 / user103 / Approve?` | `finance_report_reader` — read-only Finance reports, tenant A |
| No owner shown | Explicit role owner and data owner |
| No expiry shown | Expiration and linked assignment need |
| No effective permissions | `report:read`; no export |
| Unknown if used | Usage signal, confidence, and timestamp |
| Clicking KEEP/REVOKE unexplained | Risk-based reason codes and justifications |
| Post-decision result hidden | Remediation task and verified status |

**Adding more columns is not automatically better.** Show only meaningful, reliable, authorized data; protect sensitive HR/PII details.

## 15. Preventing Rubber-Stamping Without Creating Overload

**Rubber-stamping** is when reviewers bulk-confirm access without inspecting business need or real risk.

### 15.1. Warning Signals

- Huge numbers of items marked KEEP in unrealistic timeframes.
- Missing reason codes on privileged access.
- Reviewers handling items outside their span of control.
- Roles displayed solely as meaningless technical IDs.
- Zero items marked `NEEDS_INFO` despite missing data.
- KEEPs submitted for Leavers or expired contractors.
- Someone self-reviewing their own role.
- Large gaps between KEEP decisions and SoD/unexpected-access findings.

### 15.2. Concrete Improvements

- Assign **appropriate owners** and cap workloads.
- Require justification for privileged roles or anomalies.
- Sort **high-risk items first**.
- Require inspecting permission sets before certifying high-risk roles.
- Provide `INVESTIGATE` when data is insufficient.
- Permit bulk decisions only on **uniform, low-risk groups allowed by policy**.
- Post-campaign sampling: audit high-risk or unclear-mapping KEEP items.
- Feed findings back into role engineering, access requests, and HR lifecycle.

### 15.3. Never Treat Click Timing as Absolute Proof

A reviewer might prepare offline and click fast, or click slowly without reading. Behavioral signals merely **highlight cases for inspection**, never automatically proving fraud or misconduct.

## 16. Clear Decision Semantics: KEEP, REVOKE, MODIFY, INVESTIGATE

| Decision | Required Conditions | Outcome to Track |
|---|---|---|
| **KEEP** | Valid need, role/scope, and policy | Attestation with evidence and validity term |
| **REVOKE** | Access unjustified or policy-violating | Removal task and target readback |
| **MODIFY** | Lower role, different scope, or shorter TTL needed | Revoke old portion, grant new portion if permitted |
| **INVESTIGATE** | Missing/conflicting data | Owner, deadline, never auto-certify |
| **EXCEPTION_REQUESTED** | Special need requiring separate approval | Independent review, compensating controls, expiry |
| **ALREADY_REVOKED** | Readback confirms access already gone | Link evidence, avoid redundant replay |
| **SUPERSEDED** | Newer JML/policy made item obsolete | Never use old decision to re-grant |
| **UNVERIFIED** | Cannot verify access at target | Exception + remediation owner |

**KEEP is not a permanent grant**, and **REVOKE is not proof of removal**.

### 16.1. When a Reviewer Chooses MODIFY

An employee still needs to read reports without exporting. Rather than deleting the role outright, the workflow can:

1. Revoke `report_exporter`.
2. Confirm `report_viewer` is policy-compliant.
3. Grant the new role after SoD/approval checks.
4. Read back target privileges, verifying **export absent, read correctly scoped**.

## 17. Managing Time-Bound Exceptions and Waivers

Recertification will encounter edge cases: emergency support, project handovers, legacy accounts, and operational obligations.

A valid exception should contain:

- `exception_id` and affected privileges/scope.
- Business justification, risk level, and evidence.
- Business owner + Security/Approver per policy.
- Effective date and `expires_at`.
- Compensating controls: MFA, PAM sessions, monitoring, or network segmentation.
- Exit plan for the exception.
- Enforcement status and next review date.

### 17.1. Never Use Exceptions as Permanent Workarounds

An endlessly renewed exception keeps a role that should be revoked alive year after year. Systems should **alert on renewal counts**, demand root-cause analysis, and consider redesigning roles/workflows instead of ignoring them.

### 17.2. Leavers Must Not Retain Access From Old Waivers

Once a relationship ends, Leaver policy can **invalidate exception-granted access** regardless of recertification schedule. Any post-Leaver retention requires a distinct, explicitly justified source and condition—never inferred from an active-employment waiver.

## 18. Safe Automation in Recertification

**Automation** cuts manual work wherever data is accurate and policies are approved.

### 18.1. Steps Well-Suited to Automation

- Collecting entitlements across IdP, SCIM, SaaS, cloud, and PAM.
- Normalizing identity/account mappings.
- Cross-checking HR relationships and current assignments.
- Calculating role scope, owners, risk tiers, and SoD signals.
- Grouping items by reviewer and risk.
- Reminding/escalating overdue items.
- Generating idempotent revoke/modify tasks.
- Performing readback after connector updates.
- Tracking expiring exceptions and recurring drift.
- Generating scoped evidence/audit reports.

### 18.2. Cases That Must Never Be Arbitrarily Auto-Approved

- Admin roles or roles able to grant further roles.
- Sensitive data exports.
- Access with SoD conflicts.
- Unmapped or mis-mapped users/targets.
- Ownerless roles or unclear business purpose.
- Cross-tenant or cross-environment access.
- Expired waivers awaiting re-evaluation.
- Items with conflicting source data.

### 18.3. Recommendations Are Not Final Decisions

A system may suggest `REVIEW_PRIORITY=HIGH` or `SUGGEST_REVOKE` for long-unused roles, yet **decisions must obey policy, authorized parties, and impact checks**. Never treat “AI thinks it is unused” as enough basis to delete production roles or auto-retain access.

## 19. Improving Campaign Closure via Verified Remediation

**Common design flaw:** closing campaigns once 100% of reviewers clicked buttons. If 50% of REVOKE decisions never executed, risk persists.

### 19.1. Completion Types

| Type | What Is Confirmed | What Cannot Be Concluded |
|---|---|---|
| **Decision completed** | Reviewer made a valid decision | Target updated access |
| **Remediation applied** | Connector/target reported update | Effective access is accurate on all paths |
| **Remediation verified** | Readback matches desired state | Out-of-scope systems are accurate |
| **Campaign closure with exceptions** | Unresolved failures have owners and deadlines | Does not mean all access is secure |

### 19.2. Reference Task States

```mermaid
stateDiagram-v2
    [*] --> DECIDED
    DECIDED --> TASK_CREATED: REVOKE / MODIFY
    TASK_CREATED --> DISPATCHED: Connector calls target
    DISPATCHED --> APPLIED: Target acknowledges
    DISPATCHED --> UNKNOWN: Timeout / unclear outcome
    UNKNOWN --> VERIFYING: Readback before retry
    APPLIED --> VERIFYING: Reconcile
    VERIFYING --> VERIFIED: Desired state matches
    VERIFYING --> RETRY_PENDING: Target mismatch
    RETRY_PENDING --> DISPATCHED: Valid retry
    RETRY_PENDING --> ESCALATED: Budget/SLA exceeded
    ESCALATED --> VERIFYING: Owned remediation
    DECIDED --> ATTESTED: KEEP with evidence
    ATTESTED --> [*]
    VERIFIED --> [*]
```

**Never flip `UNKNOWN` to `FAILED` or `VERIFIED`** on timeout. The command may have applied; read target state first before retrying.

## 20. Connecting Remediation to SCIM, APIs, and Role Mappings

When entitlements are managed via **SCIM Group**, workflows can remove one membership following a REVOKE decision.

Illustrative example:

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

The provider must support `Groups`, `PATCH`, and the matching filter expression. **Never use `remove path=members` to remove one individual** if that clears all members.

### 20.1. Reconciliation Does Not Stop at SCIM Groups

A person can retain access through:

- Local SaaS roles untouched by SCIM group removal.
- Nested or dynamic groups re-adding membership.
- Privileged roles/eligibility in PAM.
- App sessions or already-issued tokens.
- API keys/PATs/SSH keys unbound to IdP groups.

**Verified revocation decisions must state exact scope**: e.g., group absent at target A, local role absent at app B, session at C closed or uncheckable.

## 21. Improving Alongside the Joiner Lifecycle

At onboarding, systems may automatically grant baseline roles per policy. If default roles are too broad, recertification campaigns repeatedly produce REVOKE findings.

### 21.1. Finding Upstream Causes

Warning signals:

- Many Joiner roles are immediately revoked in the first cycle.
- Roles granted prior to `effective_at`.
- Export/admin rights bundled inside baseline roles.
- Duplicate accounts from email mapping.
- Account activation lacking readback.

Proper fixes are **repairing role catalogs, approval rules, and JML provisioning**, rather than asking reviewers to keep removing repeated erroneous roles.

### 21.2. Pre-Hire Does Not Mean Premature Access

Accounts can be created to prepare devices prior to start date, yet policy may require **keeping business entitlements inactive**. Campaigns or automated checks should distinguish account created, account enabled, role assigned, and access effective.

### 21.3. Identity Proofing Data

If uncertain whether an app account belongs to the verified person, halt auto-certification and fix mapping. Recertification cannot fix a **wrong identity link** by clicking KEEP.

## 22. Improving Alongside the Mover Lifecycle

**Mover** commonly creates residual access when workflows add new roles yet forget removing old ones.

Example:

```text
Before:
  sales_report_viewer
  sales_exporter

After valid change:
  finance_report_viewer

Desired roles:
  finance_report_viewer

Observed roles:
  sales_exporter
  finance_report_viewer

Recertification finding:
  sales_exporter = UNEXPECTED_ROLE
```

### 22.1. Shifting from Cleanup to Prevention

When the same leftover-role bug repeats across cycles:

1. Fix **desired roles** calculation for current assignments.
2. Create paired **revoke old / grant new** tasks.
3. Check SoD when privileges overlap.
4. Reconcile targets after Mover.
5. Trigger event-driven reviews for unresolved exceptions.
6. Track **`Mover leftover-role count`** next cycle.

### 22.2. Multiple Assignments

One person may concurrently serve two projects or contracts. Never wipe all old access when one assignment ends if **another valid source remains**; verify scope and grant provenance.

## 23. Improving Alongside the Leaver Lifecycle

**Leaver** is a high-priority termination condition; access persisting past departure date is a risk signal and root cause to investigate.

### 23.1. What Recertification Uncovers

- IdP account disabled yet local SaaS role remains.
- PAM eligible role or checkout unclosed.
- Personal tokens/PATs/SSH keys still working.
- Guest assignments in external tenants unrevoked.
- Service accounts still listing departed staff as owners.
- Retry jobs from Joiner/Mover re-adding roles after Leaver.

### 23.2. Never Wait for Reviewers to Decide Keep or Remove

An authoritative Leaver event must trigger offboarding **immediately when effective** per policy. Recertification can:

- Discover out-of-connector entitlements.
- Verify per-target offboarding.
- Open remediation for residual access.
- Aggregate root causes to fix lifecycle pipelines.
- Report elapsed time from Leaver to `REVOKED_VERIFIED`.

### 23.3. Departed Person vs. Workload Ownership

A technical owner of a service account leaving **does not mean the service account must auto-delete**. Hand over ownership, revoke personal admin rights, evaluate secret rotation, and confirm the workload still serves a valid purpose.

## 24. Role of IdP, MFA, SSO, RBAC/ABAC/PBAC in Improvement

| Component | Contribution to Recertification | What It Does Not Prove Alone |
|---|---|---|
| **HRIS/VMS** | Working relationships and JML events | All targets updated |
| **IdP/Directory** | Accounts, groups, authentication status | Local SaaS roles revoked |
| **MFA** | Stronger authentication assurance at access | Person still needs the role |
| **SAML/OIDC SSO** | Sessions/tokens and claims at issuance | Old tokens lost access after Mover |
| **SCIM** | Reads/updates Users/Groups | Non-SCIM permissions/credentials changed |
| **RBAC** | User–Role/Role–Permission mappings | Tenant/resource scope automatically protected |
| **ABAC/PBAC** | Policies on attributes, actions, and context | Every PEP enforces accurately |
| **PAM/Vault** | Privileges, checkouts, JIT, and credentials | Check-in invalidated static passwords |
| **Reconciliation** | Reads actual state, detects drift | Unobserved systems are safe |

### 24.1. Improving Coverage Layer by Layer

Programs should maintain a **coverage matrix**: which apps read users/groups, local roles, direct grants, sessions, or privileged credentials. Never report “100% coverage” if SCIM syncs only accounts while missing effective permissions.

## 25. Reviewing Privileged, Service, and Break-Glass Accounts

### 25.1. PAM/JIT Privileges

Reviews should separate:

- **Eligible:** allowed to request the privileged role.
- **Active:** currently activated within an interval.
- **Effective:** target actually permits admin actions.
- **Credential checkout:** static secret retrieved or brokered session opened.
- **Revoked/rotated:** credentials/roles/sessions no longer usable within verified scope.

Infrequent usage does not prove a **break-glass** account is excess; yet emergency access needs owners, monitoring, testing, and post-use audit.

### 25.2. Service Accounts and Workload Identities

For bots and CI/CD:

- Service catalog/CMDB as source of identity and purpose.
- Active technical/business owner.
- Scope of cloud roles, DB roles, API tokens, and vault access.
- TTL, renewal, credential rotation.
- Production/staging and tenant isolation.
- Decommissioning plan when workloads retire.

### 25.3. Privileged Recertification Must Never Blindly Auto-KEEP

Privileged roles carry large blast radii. Automation can prepare evidence, yet retention decisions normally need authorized approvers and SoD checks per policy.

## 26. Raising Quality Through Role Engineering

If everyone holds 30 cryptic micro-roles or one overly broad `admin_all`, reviewers struggle to decide accurately.

### 26.1. Signs the Role Catalog Needs Refactoring

- Roles lack owners/descriptions.
- Role names do not reflect function.
- Multiple similar roles with hard-to-explain permission differences.
- Roles bundle unrelated or SoD-conflicting permissions.
- Roles tailored per individual (role explosion).
- Roles shared across tenants without scope.
- Business-to-technical role mappings lack versioning.
- Baseline roles bundle export or administrative capabilities beyond need.

### 26.2. Improvement Process

1. Analyze effective access and recurring REVOKE/MODIFY findings.
2. Structure roles around **business duties**, separating business vs. technical roles.
3. Define least-privilege permissions and scopes.
4. Inspect hierarchies, nested groups, and SoD.
5. Attach owners, versions, and grant/revoke rules.
6. Pilot with a representative group.
7. Migrate roles carefully without over-granting during transition.
8. Reconcile and monitor recertification finding counts in the next cycle.

**A single Role–Permission Assignment (PA) change** can impact hundreds of users simultaneously; never treat it like editing one user's assignment.

## 27. Data and Evidence in an Improved Review Item

An illustrative review item should include sources and versions sufficient for reviewer confirmation.

```json
{
  "campaign_id": "RECERT-2026-Q4",
  "item_id": "RC-1042-09",
  "snapshot": {
    "snapshot_id": "SN-2026-11-23",
    "captured_at": "2026-11-23T02:00:00Z",
    "collector_status": "COMPLETE",
    "source_version": 44
  },
  "subject": {
    "identity_id": "I-1042",
    "identity_type": "EMPLOYEE",
    "relationship_status": "ACTIVE",
    "current_assignment": "FINANCE_REPORTING"
  },
  "entitlement": {
    "target_system": "reports-saas",
    "target_account_id": "saas-user-1042",
    "role_id": "sales_exporter",
    "role_version": "v3",
    "scope": "tenant-company/sales",
    "grant_source": "DIRECT_APP_GRANT",
    "risk_tier": "HIGH"
  },
  "signals": {
    "recent_mover": true,
    "sod_conflict": false,
    "owner_known": true,
    "effective_access_observed": true
  },
  "review": {
    "reviewer_id": "I-2201",
    "decision": "REVOKE",
    "reason_code": "OLD_PROJECT_NO_LONGER_NEEDED",
    "decided_at": "2026-11-23T09:15:00Z"
  },
  "remediation": {
    "task_id": "RV-755",
    "status": "VERIFYING",
    "verified_at": null
  }
}
```

This is an **illustrative schema**, not an official JSON standard. Never store passwords, access tokens, cookies, salary data, or unnecessary personal information in items/audits.

### 27.1. Separate Snapshot from Current State

Reviewers must know **which snapshot** they inspected, while remediation workers must verify **the latest state and policy**. A Nov 1 snapshot item must not dispatch grant commands on Nov 20 if HRIS confirmed Leaver on Nov 15.

## 28. Improved Data Model Supporting Traceability

Minimum logical entities:

| Entity | Function |
|---|---|
| **Campaign** | Scope, review cycle, owner, and status |
| **ReviewItem** | Subject–entitlement–scope at snapshot |
| **ReviewerAssignment** | Who holds authority to decide |
| **DecisionEvent** | KEEP/REVOKE/MODIFY and rationale |
| **RemediationTask** | Target operation, owner, retries, and deadline |
| **VerificationEvidence** | Observed actual access and verification scope |
| **RiskSignal** | SoD, Mover, privileged, ownerless |
| **Exception** | Time-bound waiver, compensating controls |
| **SourceVersion** | HRIS/role/policy/collector versions |
| **ImprovementFinding** | Root cause, process fix, post-fix metrics |

### 28.1. Identifiers

Use `campaign_id`, `review_item_id`, `identity_id`, `target_account_id`, `entitlement_id`, `policy_version`, `source_version`, and `correlation_id`. Across multi-queue flows, every event must tie back to the reviewer decision and target evidence.

### 28.2. Never Overwrite History

If an item moves `REVOKE_DECIDED` → `FAILED` → `VERIFIED`, retain **event history** with timestamps and actors rather than storing only final state, enabling SLA and failure analysis.

## 29. Measuring Metrics With Transparent Denominators and Definitions

Never rely on one single `campaign_completion_percent` KPI.

### 29.1. Formulas to Keep Separate

```text
Decision completion rate
  = items_with_valid_decisions / reviewable_items

Verified remediation rate
  = revoke_or_modify_items_verified / all_revoke_or_modify_items

Coverage rate
  = in_scope_entitlements_observed / expected_in_scope_entitlements

Owner coverage
  = roles_with_valid_owner / roles_in_scope

SLA breach rate
  = overdue_items / items_with_applicable_sla

Repeat finding rate
  = recurring_findings / comparable_findings_in_previous_period
```

**Denominators need trustworthy sources.** Without knowing expected total entitlements, you cannot claim 100% coverage merely by dividing collected items by themselves.

### 29.2. Improvement KPI Table

| KPI | What It Reflects | Read Alongside |
|---|---|---|
| Decision completion | How many items reviewers decided | Context/SoD quality |
| Verified remediation | How much removal-slated access truly disappeared | Coverage and exceptions |
| Leaver residual access age | How long residual access persists post-Leaver | Identity mapping accuracy |
| Mover leftover role | Privilege creep after transfers | Multiple assignments |
| Privileged review coverage | Whether privileged roles are overseen | PAM/credential scope |
| Average reviewer workload | Overload and UX | Item risk mix |
| Unverified item age | How long tasks lack evidence | Connector capability |
| Role owner coverage | Whether governance has accountable owners | Role version/quality |
| SoD conflict closure | Conflicts resolved | Transaction-level SoD |
| Repeat remediation finding | Whether bugs recur next cycle | Lifecycle root causes |

### 29.3. Use Medians and Percentiles

Average revocation time hides outliers taking weeks. By risk tier, track **medians and P95/P99**, plus owned outliers. Never pool high-privilege Leavers with low-risk entitlements and declare overall averages met.

## 30. Root-Cause Analysis Method

Effective improvement traces **why bad access was created and lingered**, not merely closing one item.

### 30.1. “5 Whys” Example for Sales Role Remaining After Mover

1. Why does Linh still hold `sales_exporter`? Target SaaS holds the direct role.
2. Why does the target keep it? Mover connector only added the Finance role.
3. Why wasn't Sales removed? Workflow computes `roles_to_grant` only.
4. Why does workflow omit revokes? Desired-state rules lack two-way diffs.
5. Why wasn't it caught early? No post-Mover reconciliation/alert exists.

Required improvement actions:

- Fix **desired role calculation**.
- Add revoke tasks and readback.
- Add tests for simultaneous Mover grant/revoke.
- Add metric `Mover leftover role count`.
- Verify findings stop recurring post-fix.

### 30.2. Root Cause Categories

- **Source data:** HRIS/VMS wrong or delayed.
- **Identity matching:** mis-correlated accounts.
- **Policy design:** overly broad roles or missing SoD.
- **Workflow:** missing approvals, revokes, expiries, or owners.
- **Integration:** insufficient SCIM/API privileges or errors.
- **Verification:** inability to read effective access.
- **Human process:** overloaded reviewers/missing context.
- **Credential/session:** residual tokens, PATs, SSH keys.

One finding can have multiple causes; prioritize fixing **the upstream source generating the error** rather than one-off cleanups.

## 31. Piloting Improvements Without Broadening Access

Run **pilots** on a bounded set of roles/apps before rolling changes enterprise-wide.

### 31.1. Pilot Design

- Pick cohorts of **comparable risk tier and complexity**; never mix privileged and low-risk.
- Record baseline verified revocation rate, reviewer time, data completeness, and error rates.
- Pilot dashboards displaying **role descriptions, grant paths, and last-used signals**.
- Monitor reviewer outcomes; cross-check against owner/target evidence.
- Verify legitimate users did not lose needed access by mistake.
- Roll out widely only after risk and operational metrics pass approved thresholds.

### 31.2. Before/After Evaluation Example

| Metric | Before (Illustrative) | After Pilot (Illustrative) | Notes |
|---|---:|---:|---|
| Items with role description | 60% | 98% | Better collector/catalog quality |
| Decision completed | 85% | 93% | Driven by UX/owner mapping |
| REVOKE verified | 52% | 91% | Added readback and connector remediation |
| Unmapped accounts | 45 | 12 | Identity matching fixed |
| Overdue privileged items | 18 | 4 | Escalation and risk priority added |
| Review time per item | 4 min | 3 min | Achieved without blind auto-KEEP |

**Numbers are hypothetical to illustrate measurement**, not real baselines or universal benchmarks.

### 31.3. Pilots Must Never Auto-Grant Access

Never run A/B tests letting one user cohort access sensitive data while another is blocked outside policy. Test **review UX/workflows**, never relaxing production authorization without formal approval and risk controls.

## 32. 30–60–90 Day Improvement Roadmap (Illustrative)

A short-term plan adaptable to resources:

| Phase | Focus | Verifiable Outputs |
|---|---|---|
| **Days 1–30: Baseline** | Inventory roles/targets, owners, KPIs, review data and old gaps | Coverage matrix, root-cause backlog, risk tiers |
| **Days 31–60: Pilot** | Improve context, reviewer routing, SoD, remediation/readback on priority apps | Pilot scorecard, verified revokes, negative tests |
| **Days 61–90: Scale** | Expand connectors/roles, event-driven triggers, dashboards, audit workflows | Rollout evidence, KPIs vs. baseline, ops playbooks |

### 32.1. First 30 Days Tasks

1. Appoint program owner.
2. Classify apps/roles by risk.
3. Inventory target accounts and effective privileges.
4. Analyze 10–20 high-impact findings (count scaled to org size).
5. Identify missing data sources and connectors lacking readback.
6. Baseline decision/verification/Leaver residual access metrics.
7. Lock improvement backlog with owners and deadlines.

### 32.2. Pilot Tasks

- Update UI to display role scope and grant sources.
- Test SoD and self-approval guards.
- Generate remediation tasks for REVOKE/MODIFY.
- Add SCIM/API readback and `UNKNOWN` handling.
- Add Leaver/Mover stale-role alerts.
- Verify valid rights from alternate assignments are not deleted.

### 32.3. Scaling Gate Criteria

Never expand automation while **identity mapping is ambiguous, owners are missing, or actual outcomes cannot be measured**. Fix the data foundation first.

## 33. Sample Case: Optimizing Finance Access Recertification

An enterprise operates:

- HRIS tracking staff.
- IGA managing business roles and campaigns.
- IdP/SSO/MFA protecting sign-in.
- Accounting SaaS with SCIM Groups and local roles.
- PAM governing `production_admin`.
- Service catalog managing workloads.

### 33.1. Initial State

The prior campaign had 1,200 items. Reviewers saw only role codes and usernames; 95% were KEEP. Yet:

- Movers retained `sales_exporter`.
- Some local roles sat outside IGA.
- REVOKE decisions lacked readback.
- Service accounts listed departed owners.
- One privileged account had an expired JIT grant whose session went unchecked.

### 33.2. Data and Scope Improvements

The IAM team:

1. Bound HR assignments to exact target account IDs.
2. Added a SaaS local-role collector.
3. Classified `invoice_approver`, `finance_exporter`, and `production_admin` as priority review tiers.
4. Displayed permission sets, tenants, projects, grant sources, and SoD flags to reviewers.
5. Created event-driven items on Mover/sponsor changes.

### 33.3. Decision Improvements

Reviewers saw Linh moved to Finance while holding `sales_exporter`. They picked `REVOKE` with reason `OLD_ASSIGNMENT`. Another person kept `invoice_approver` matching duties, receiving `KEEP` with justification; transaction-level SoD still verified invoice approver differed from creator.

### 33.4. Execution Improvements

IGA dispatched revoke tasks to SaaS. SCIM Group removed membership, yet the local SaaS role lingered. Dashboard reported `REMEDIATION_PARTIAL`, refusing to mark `VERIFIED`. The Application Owner removed the direct grant and read back state.

### 33.5. Outcomes to Track

- Post-Mover legacy Sales rights declined.
- Direct grants outside IGA surfaced and remediated.
- Verified REVOKEs rose while exception backlog shrank.
- Service accounts transferred owners without workload outages.
- Privileged sessions/leases verified within scope.
- Fewer repeat root-cause findings next cycle.

This is a **hypothetical case**, not measured data from a real enterprise.

## 34. Automating Remediation: Safe Pseudocode

A recertification task should never blindly use an old decision while ignoring current JML/policy sources.

```text
function processRecertificationTask(itemId):
    item = loadReviewItem(itemId)
    identity = loadCurrentAuthoritativeIdentity(item.identityId)
    role = loadRoleDefinition(item.roleId)
    policy = loadCurrentPolicy()

    if item.state in {VERIFIED, SUPERSEDED}:
        return

    if role.version != item.snapshotRoleVersion:
        mark(item, REEVALUATION_REQUIRED)
        return

    if item.decision == KEEP:
        if not currentRelationshipAllows(identity, item.roleScope):
            mark(item, SUPERSEDED_BY_JML)
            enqueueLifecycleRevocation(item)
            return
        recordTimeBoundAttestation(item)
        return

    if item.decision in {REVOKE, MODIFY}:
        desired = calculateDesiredEntitlement(
            identity, role, item.scope, policy
        )
        account = resolveVerifiedTargetAccount(
            item.identityId, item.targetSystem, item.tenant
        )

        if account == UNKNOWN:
            mark(item, UNVERIFIED)
            assignInvestigationOwner(item)
            return

        observed = readTargetEntitlement(account, item.roleId)

        if observed == desired:
            mark(item, VERIFIED)
            recordEvidence(item, observed)
            return

        dispatchAuthorizedIdempotentRemediation(item, desired)
        mark(item, VERIFYING)
```

This is **illustrative pseudocode expressing principles**, not a complete production function. Real implementations must handle **multiple assignments, prioritized revoke events, optimistic concurrency, queue retries, partial failures, target-specific semantics, and timeouts**.

### 34.1. Never Let KEEP Checks Block Leavers

When HRIS confirms Leaver, offboarding must revoke access **independently of pending KEEP review items**. An old review event must never “resurrect” expired privileges.

## 35. Handling Out-of-Order Events and Stale Grants

A dangerous example:

1. Campaign snapshot shows Linh active with role `finance_reader`.
2. Reviewer chooses KEEP.
3. HRIS emits Leaver version 51.
4. IAM removes the role and disables the account.
5. Recertification worker retries an operation from version 50, **accidentally re-assigning the role**.

Solutions:

- Review items carry `snapshot_version` and `source_version`.
- Grant/revoke tasks carry `idempotency_key`, target ID, and tenant.
- Before any grant, check **current desired state**, especially JML.
- Mark stale jobs `SUPERSEDED` instead of replaying.
- After timeouts, **read back** before retrying.
- Never assume end-to-end exactly-once merely because a queue has idempotency.
- Prioritize **deny/offboarding** paths for valid Leavers.
- Audit from decision through operation and verification.

### 35.1. Snapshots vs. Current State Do Not Replace Each Other

**Snapshots** prove what the reviewer saw. **Current state** determines whether the proposed action remains valid today. Keep both; never overwrite snapshots and erase trails, nor execute blindly against stale snapshots.

## 36. Data Security and Privacy During Improvement

Recertification blends HR data, system permissions, and sometimes usage signals. Minimize collection and access.

### 36.1. Protection Principles

- Show reviewers only information **needed to decide**.
- Never expose passwords, bearer tokens, SSH keys, or secrets in dashboards.
- Do not log full request headers, session cookies, or sensitive payload contents.
- Scope campaign visibility by owner, tenant, role, and purpose.
- Audit who views/edits/exports review data.
- Set retention for snapshots, decision evidence, and recordings per policy.
- Pseudonymize data when used for improvement experiments where appropriate.
- Never place sensitive production data in poorly secured pilot environments.
- Protect webhooks/events with source authentication, integrity, and replay defense.
- Ensure suggestion/automation tools cannot become approval/SoD bypasses.

### 36.2. Evaluating “Last Used” Properly

`last_used_at` data may be incomplete: access used by scheduled jobs or only in emergencies. Reviews should note **confidence and measurement source**, never assuming zero access logs means the entitlement was never used.

## 37. Mistakes When Improving Recertification

| Mistake | Consequence | Better Improvement |
|---|---|---|
| Optimizing completion rate alone | Rubber-stamping | Measure decision quality and verified remediation |
| Auto-KEEP overdue items | Extends erroneous access | Escalations and independent reviews |
| Relying on HRIS for all identities | Misses bots/guests | Service catalogs/VMS/sponsors |
| Reviewing IGA roles only | Misses direct grants/local roles | Collect observed effective access |
| Using email as mapping ID | Mis-links accounts | Stable IDs + tenant/target mapping |
| Treating SCIM HTTP 200 as revoked | Local tokens/roles persist | Target readback and verification scope |
| Deleting accounts lacking HR records | Breaks workloads | Check owners/CMDB first |
| Auto-removing roles just because rarely used | Loses valid emergency access | Owner/risk assessment |
| Letting managers review unexplained role codes | Blind approvals | Business descriptions + permissions |
| Bulk-approving privileged roles | Masks SoD/overprivilege | Independent reviewers and controls |
| Focusing on grants while ignoring revokes | Post-Mover privilege creep | Two-way desired-state diffs |
| Unversioned snapshots | Stale decisions | Current-state revalidation |
| Retrying old grants after Leaver | Unlawful re-provisioning | Superseded detection |
| Fixing single findings manually | Bugs recur across cycles | Root-cause fixes in policy/lifecycle |
| Not measuring coverage gaps | False 100% dashboards | Coverage matrix + exceptions |
| Changing role PA without impact analysis | Mass disruption | Role governance and controlled rollouts |
| Unowned remediation | REVOKE lingers forever | SLAs, escalation, readback |
| Running pilots solely on approval speed | Misses wrongful revokes | Security regression & verified outcomes |

## 38. Improvement Program Test Matrix

| Scenario | Expectation |
|---|---|
| Unauthorized reviewer | Blocked from deciding |
| Prohibited admin role self-certification | Blocked per SoD |
| Review item shows only role code without description | NEEDS_INFO or owner adds context |
| Active user, duties match | Justified KEEP |
| Old role post-Mover | REVOKE/MODIFY with exact scope |
| User holds two valid assignments | Justified privileges remain unrevoked |
| Leaver user yet snapshot shows active | Offboarding prevails; item superseded |
| Role PA changed post-snapshot | Re-evaluate role version before remediation |
| SaaS target has local role outside IGA | Collector/reconciliation catches it |
| Nested group keeps granting after direct revoke | Detects remaining effective access |
| Connector lacks permission to read roles | UNVERIFIED, coverage gap and owner |
| SCIM PATCH times out yet already applied | Readback before retry |
| REVOKE succeeds in IGA yet target unchanged | Never mark VERIFIED |
| Privileged JIT expired TTL yet session remains | Investigate effective privilege and terminate if needed |
| Bot owner departs | Transfer owner/rotate secrets, never blindly delete bot |
| Rarely used break-glass | Dedicated governance review, no blind auto-REVOKE |
| Unresponsive reviewer past due | Escalate, never auto-KEEP |
| Bulk review on admin privileges | Policy controls never bypassed |
| Auto-suggestion wrongly proposes REVOKE | Reviewer inspects evidence, no blind auto-delete |
| Grant task from old campaign retries after Leaver | SUPERSEDED, no re-grant |
| Shared role permissions altered | Impact analysis and controlled deployment |
| Same Mover bug repeats next cycle | Repeat-finding metric flags unfixed root cause |
| Audit log contains bearer token | Redaction/secret detection fails test |
| Coverage denominator uses only collected items | Invalid coverage without expected inventory |
| Pilot cuts review time yet raises wrongful revokes | Halt rollout |
| Campaign closes while critical revokes unverified | Close with explicit exception or block full verified |
| Guest in another tenant shares role name | Scope/target ID prevents mix-up |
| “Read-only” role actually grants export | Permission mapping review catches it |
| KEEP review predating Leaver | Never blocks lifecycle revocation |
| Reviewer alters reason after sign-off | Append new decision event and audit without erasing history |

## 39. Operational Checklist for Every Improvement Cycle

Before launching or optimizing a campaign:

- **Goal:** reducing residual access, raising coverage, or fixing which reviewer errors?
- **Baseline:** captured measurement period, scope, expected inventory, and KPIs?
- **Sources:** are HRIS, VMS, IdP, SCIM, SaaS, cloud, PAM, and CMDB complete?
- **Identity:** do identity–account mappings use stable IDs and accurate tenants?
- **Entitlements:** do reviewers see role permissions, effective scope, and grant sources?
- **Risk:** are privileged, sensitive data, SoD, and exceptions prioritized?
- **Ownership:** are role/data/app/service owners and delegations valid?
- **UX:** are context, `INVESTIGATE` action, and decision rationale present?
- **Automation:** automating only parts with trusted policies, sources, and evidence?
- **JML:** are Mover/Leaver triggers and stale-grant blockers active?
- **Remediation:** tasks scoped by target, owner, idempotency, retries, and deadlines?
- **Verification:** readbacks or owned exceptions whenever verification is infeasible?
- **Audit:** snapshot, decision, policy/source versions, and target evidence complete?
- **Pilot:** tests cover both wrongful grants and wrongful revocations pre-rollout?
- **Feedback:** did prior-cycle findings drive root-cause fixes?

## 40. Principles to Remember

**Improving access recertification transforms how an organization certifies privileges and proves those decisions yielded real security outcomes.**

Key principles:

1. **Measure quality, not ticket counts:** decision completed differs from remediation verified.
2. **Raise data trustworthiness:** identity mappings, owners, role definitions, and effective access must be accurate.
3. **Prioritize by risk:** admins, SoD, data exports, local roles, Movers/Leavers, and orphan accounts.
4. **Give reviewers context:** role purpose, permission sets, scope, grant source, expiry, and risk.
5. **Never auto-KEEP on overdue:** use SLAs, escalations, and approved exceptions.
6. **Combine periodic and event-driven reviews:** catch anomalies right when assignments, roles, or owners change.
7. **Distinguish KEEP/REVOKE/MODIFY/INVESTIGATE:** each decision carries clear semantics and evidence.
8. **Automation serves governance:** automate collection, risk flagging, reminders, and readbacks; never auto-elevate.
9. **Remediate down to target systems:** verify SCIM/API/PAM operations in exact scope.
10. **Connect Joiner–Mover–Leaver:** fix upstream over-provisioning, strip old Mover roles, and revoke Leavers immediately.
11. **Include non-human identities:** service accounts, workload identities, guests, and break-glass follow dedicated owners/lifecycles.
12. **Govern snapshots vs. current state:** never reuse old approvals to re-grant access after Leaver.
13. **Fix root causes:** recurring findings signal broken role mappings, workflows, or connectors.
14. **Roll out with verification:** pilots, tests, metrics, feedback loops, and privacy controls.
15. **Claim only what evidence covers:** targets lacking readback stay UNVERIFIED/exception.

**Conclusion:** a strong recertification program is judged not merely by **the percentage of rows confirmed by reviewers**, but by **decision quality, completeness of observed privileges, and verified revocation capability**. When improved alongside **JML, IdP, SSO, SCIM, RBAC/ABAC/PBAC, PAM, service accounts, auditing, and reconciliation**, organizations eliminate rubber-stamping and, more importantly, cut **residual access** left behind by incomplete identity or business transitions.
