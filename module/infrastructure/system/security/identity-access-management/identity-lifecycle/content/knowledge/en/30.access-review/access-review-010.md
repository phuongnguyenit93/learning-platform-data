# Access Review Reporting: Measuring, Explaining, and Proving Access Has Been Reviewed

An access review campaign reports **“98% completed.”** Management feels reassured, yet auditors uncover dozens of departed employees’ accounts still holding active SaaS privileges. The issue is not the 98% arithmetic: the system counted only **Approve/Reject button clicks**, ignoring failed revocation commands, out-of-scope accounts, and lingering open sessions.

An effective **access review report** must answer completely: **who or which workload holds what access, within what scope, who reviewed it against what evidence, what they decided, whether changes actually took effect on target systems, and what risks remain open**. Reporting does more than tally closed tickets; it drives governance, auditing, and discovery of **residual access**.

This lesson belongs to the **Access review** chapter—specifically **Access review reporting**—of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. The module spans **Joiner–Mover–Leaver (JML)** identity lifecycle management, from identity proofing and account creation to provisioning, review, and revocation upon role transitions, combining **HRIS, IAM/IGA, IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing** to curb excess access.

After this lesson, learners can:

- Define **purpose, audience, scope, timestamps, and denominators** for reports.
- Distinguish **coverage, review completion, decision quality, remediation, and verified access**.
- Design **core entities**, stable identity keys, snapshots, provenance, and lineage from HR sources to target entitlements.
- Define formula-backed KPIs separating **PENDING, RETAIN, REVOKE, REDUCE, EXCEPTION, and VERIFIED** to prevent misleading metrics.
- Incorporate **privileged access, SoD, Mover/Leaver, service/workload accounts, app-local roles, and sessions/tokens** into risk reporting.
- Produce both **executive** and **operational/audit** reports with illustrative tables and owner-assigned actions.
- Apply quality checks, sensitive-data protection, decision traceability, and target revocation verification.

## 1. What Is an Access Review Report?

**Access review** confirms that assigned or effective entitlements remain aligned with **job duties, employment relationships, resource scope, sensitivity, and organizational policy**. An **access review report** synthesizes the evidence and outcomes of that process so stakeholders can decide, remediate drift, and audit.

Reports must serve at least three goals:

1. **Governance:** Access owners prove existing privileges remain necessary, approved, and policy-compliant.
2. **Security operations:** Operations teams see **which rights need removal/narrowing, which accounts remain unverified, and where residual access persists**.
3. **Audit/assurance:** Full traceability from **review scope → evidence shown to reviewers → decision → grant/revoke commands → actual target outcomes**.

### 1.1. What Reports Must Make Explicit

| Question | Mandatory Data | Common Mistake |
|---|---|---|
| **Was the right population reviewed?** | Authoritative population, target inventory, out-of-scope items. | Counting only items loaded into the campaign. |
| **Who reviewed?** | Reviewer identity, authority, timestamp, delegation. | Storing only display names or emails. |
| **Which access was reviewed?** | Effective entitlements, resources, scopes, role/permission mappings. | Logging “approved group X” without knowing what X grants. |
| **What was concluded?** | RETAIN, REVOKE, REDUCE, INVESTIGATE, EXCEPTION... | Collapsing all outcomes into “completed.” |
| **Was it executed?** | Remediation tasks and provider responses. | Assuming clicking Revoke removed access. |
| **Was real access verified?** | Readback and authorization checks at target apps. | Trusting connector HTTP 200/204 alone. |
| **What risks remain?** | Residual access, SoD, orphaned accounts, exceptions, data gaps. | Publishing rosy percentages hiding drift. |

### 1.2. Reporting Does Not Replace Controls

Reports provide **evidence and operational visibility**, not access-removal enforcement. Systems still require:

- Policies on **least privilege, RBAC/ABAC, Separation of Duties (SoD)**.
- Approval workflows and accountable owners.
- Connectors to IdP, directories, SCIM, apps, and PAM.
- Reconciliation comparing **expected state** with **actual/effective access**.
- Exception tracking, incident handling, and post-remediation verification.

## 2. Who Reads the Report and What They Need to See

A single flat table rarely satisfies every audience at the same detail level.

| Audience | Priority Question | Suitable Format |
|---|---|---|
| **Executive leadership / risk committee** | What major risks remain, and how fast is risk shrinking? | Executive summary with KPIs and top risks. |
| **IAM/IGA operations** | Which items are pending, which connectors failed, who owns fixes? | Detailed dashboard/queue by status, SLA, and owner. |
| **Business/data owners** | Is access to my owned data/resources still appropriate? | App/role/scope report with decisions and rationales. |
| **Security / PAM** | Any standing admins, SoD conflicts, JIT eligibility, or residual sessions? | Privileged/SoD risk view. |
| **HR/lifecycle operations** | Do Leavers/Movers retain access or broken mappings? | JML exceptions and status by `effectiveAt`. |
| **Audit/compliance** | Are scope, evidence, and decision lineage complete? | Audit evidence register, snapshots, and event lineage. |
| **Application owners/IT** | What must change on targets, and is live access accurate? | Remediation queue, provider status, and verification proof. |

**Presentation principle:** Summary views answer **“what is wrong and who owns it?”** while drill-downs answer **“which entitlement, from which path, decided how, and verified by what?”**

## 3. Define Scope Before Computing Percentages

Percentages mislead whenever the **population** is undefined. Pin scope across:

- **Review window:** Start, end, `reportAsOf`, timezone.
- **Org unit/tenant:** Company, business unit, project, region.
- **Identity types:** Employee, Contractor, Partner, External, Service account, Workload.
- **Applications:** IdP, directory, SaaS, on-prem, cloud accounts, databases, APIs, PAM.
- **Entitlement types:** Direct roles, group memberships, app-local grants, delegated privileges, JIT eligibility, active elevations, API credentials.
- **Risk tiers:** All access or privileged/high-risk only.
- **Exclusions:** Out-of-cycle systems, accounts, or rights with valid justification.

### 3.1. Three Sets That Must Never Be Conflated

~~~text
In-scope population
  = all rights/subject-target pairs requiring review per policy

Campaign population
  = items actually generated and routed inside the campaign

Completed decision population
  = items holding a valid reviewer decision
~~~

If 1,200 items require review, yet the campaign only generated 1,140 items and collected 1,000 decisions:

- **Coverage** = 1,140 / 1,200 = **95%**.
- **In-campaign decision completion** = 1,000 / 1,140 ≈ **87.72%**.
- **Full-population decision completion** = 1,000 / 1,200 ≈ **83.33%**.

Three metrics answer **three distinct questions**. A dashboard showing only 87.72% hides the 60 items never ingested into the campaign.

### 3.2. Defining Review Items and Denominators

A review item can follow:

~~~text
reviewItem = (
  campaignId,
  principalId,
  targetSystemId,
  entitlementId,
  resourceScopeId,
  grantPathId?  // if one permission has multiple grant paths needing separate review
)
~~~

This is a conceptual model, **not a mandatory unique key across all IGA tools**. Explicitly decide:

- Does one person holding one role via two sources count as **one effective right or two grant paths**?
- Does one role spanning three tenants count as **one or three items**?
- Does a 1,000-member group count as **one group or 1,000 subject-group assignments**?
- Does an item with two reviewers count as **one item decision or two approval steps**?

Keep denominator definitions **stable, documented, and printed in the report**. Never inflate item counts via multi-step approvals or connector retries.

### 3.3. Exclusions Must Be Justified

Excluding service principals from an Employee campaign never means **they need no review**; they belong in a dedicated **non-human privileged review**. Record **reason, policy owner, `approvedBy`, `effectiveAt/expiry`, and the compensating campaign**. Never use exclusions to artificially inflate completion rates.

## 4. Data Sources and Aggregation Architecture

Access review reporting cannot trust an IGA database alone. Combine **authoritative sources**, provisioning telemetry, and **effective target state**.

~~~mermaid
flowchart LR
    HR["HRIS / contracts<br/>JML + effective dates"] --> COR["Identity correlation<br/>Person/Engagement/Workload"]
    IDP["IdP / Directory<br/>accounts + groups"] --> INV["Entitlement inventory"]
    APP["SCIM / SaaS / API<br/>local roles + grants"] --> INV
    PAM["PAM / Cloud / DB<br/>privileges + sessions"] --> INV
    OWN["Role & resource catalog<br/>owner + SoD + risk"] --> NORM["Normalize + risk classify"]
    COR --> NORM
    INV --> NORM
    NORM --> SNAP["Campaign snapshot<br/>in-scope + exclusions"]
    SNAP --> REV["Reviewer decisions<br/>attestations + evidence"]
    REV --> REM["Grant/reduce/revoke<br/>remediation tasks"]
    REM --> VER["Target readback<br/>effective-access checks"]
    SNAP --> REP["Access review reporting"]
    REV --> REP
    REM --> REP
    VER --> REP
    REP --> GOV["Executive / Operations / Audit"]
~~~

### 4.1. Which Source Is Authoritative for What?

| Data | Typical Authoritative Source | What to Verify |
|---|---|---|
| **Person/Engagement/Start/End dates** | HRIS or contract registry. | Effective dates, worker types, avoid email matching. |
| **Subject/account mapping** | IAM, directory, verified correlation outputs. | ID namespaces, rehires, secondary accounts. |
| **Role ownership, permissions, risk** | Role catalog, app/data owners. | Version and scope. |
| **Approvals/SoD/exceptions** | IGA/workflows, security governance. | Approvers, authority, policy version. |
| **Direct account/group assignments** | Directory/IdP, apps, cloud IAM. | Nested groups, role inheritance, local grants. |
| **SCIM provisioning** | Connector/provider logs and readback. | Responses do not always mean live enforcement changed. |
| **Privileged/JIT access** | PAM/PIM and target cloud/admin systems. | Eligible vs. activated, sessions, secrets. |
| **Effective authorization** | APIs/apps and enforcement points. | Is invalid access actually denied? |

**A downstream source can be a stale copy, not a source of authority.** IdP department claims sync from HRIS; a valid token signature does not prove the claim remains current post-Mover.

## 5. Identity Keys and Data Granularity

Reports must avoid opposite traps: **double-counting privileges** and **dropping distinct grant paths**.

| ID | Purpose | Pitfall to Avoid |
|---|---|---|
| **personId** | Identifies a verified individual. | Merging two people via recycled emails. |
| **engagementId** | Distinguishes separate employment/contract stints. | Restoring prior-stint access upon rehire. |
| **subjectId** | Canonical IAM identifier. | Assuming uniqueness across all tenants/issuers. |
| **accountId** | Account in IdP/directory/app. | Treating two accounts of one Person as two independent reviewers. |
| **workloadId / principalId** | Non-human identity. | Counting by human custodian instead of workload. |
| **entitlementId / permissionId** | Target system permission. | Guessing from display group names. |
| **resourceScopeId** | Tenant, project, resource, environment. | Equating single-project admin with org-wide admin. |
| **grantPathId** | Direct/inherited grant path. | Removing one group while leaving a local grant intact. |
| **reviewItemId** | Policy-defined review unit. | Spawning duplicate rows from retries or multi-reviewers. |
| **decisionId/remediationId** | Decision and remediation task. | Counting decisions as new entitlements. |

### 5.1. Example: Multi-Path Access

~~~text
Person P-1042
  → app-account app-user-88
      → IdP Group finance-admins → App role admin
      → Direct app role admin (manually assigned)
      → Local API key with scope report.export
~~~

When a reviewer selects **REVOKE admin**, dropping the IdP group leaves the direct role and API key intact. Reports must capture **the effective access targeted for removal** alongside **all contributing grant paths**; otherwise one successful connector run falsely reports the privilege gone.

### 5.2. Separating Human and Non-Human Identities

Human identities link to **Person/Engagement**, whereas workloads link to **service principals, workloads, `ownerTeam`, and decommission dates**. Never drop workloads for lacking `employeeNumber`, and never assume a departed owner means a live workload is obsolete while active consumers exist.

## 6. Snapshots, Timestamps, and Reproducibility

Reports must specify **when data was captured**. Monday morning’s numbers can differ from Tuesday afternoon’s because:

- HRIS emitted new Movers/Leavers.
- Permissions were added to a role.
- Reviewers updated decisions.
- Connector retries succeeded.
- Target accounts/groups changed directly.
- Stale tokens or sessions expired.

### 6.1. Timestamps to Persist

| Field | Meaning |
|---|---|
| **campaignStartAt, campaignDueAt** | Campaign window and decision due date. |
| **snapshotAt** | Timestamp freezing initial items and evidence. |
| **reportAsOf** | Aggregation cutoff time, displaying timezone. |
| **sourceObservedAt / sourceVersion** | When source data was read and at which revision. |
| **effectiveAt** | When JML/assignment changes take effect. |
| **decisionAt** | When reviewer decided. |
| **remediationDueAt** | Deadline to execute grant/revoke/reduce. |
| **providerUpdatedAt** | When target recorded the change, if evidenced. |
| **verifiedAt** | When live access was read back/confirmed. |
| **exceptionExpiresAt** | When exceptions expire/require re-approval. |

**Never compare dates across ambiguous timezones.** A Vietnam employee’s start date may use **Asia/Ho_Chi_Minh**, while connector logs emit UTC. Define explicit policies for **date-only** values, shifts, and effective instants.

### 6.2. Snapshot Reports vs. Live Reports

| Type | When Used | Limitation |
|---|---|---|
| **Snapshot at campaign close** | Cycle evidence, sign-off, audit reproducibility. | Captures one point in time, not permanent live state. |
| **Operational live dashboard** | Tracking open items, retries, residual access. | Shifts continuously; requires `as-of` and freshness. |
| **Period-over-period trend** | Comparing progress and SLAs. | Requires normalized populations and KPI definitions. |
| **Exception register** | Tracking unclosed post-campaign risks. | Must never disappear simply because a campaign closed. |

Critical rows should link **source references, versions, and snapshots** so auditors can reconstruct “at that moment, what did the reviewer know?”

## 7. Lifecycle of a Review Item: Decisions Differ from Outcomes

For accurate reporting, separate three status layers:

1. **Review workflow state:** Is the item awaiting a reviewer or decided?
2. **Remediation state:** Is an access update required, and was the command sent?
3. **Access verification state:** Does live target access match expected state?

### 7.1. Proposed State Table

| Layer | Illustrative Values | Meaning |
|---|---|---|
| **Review** | `IN_SCOPE`, `ASSIGNED`, `PENDING`, `DECIDED`, `EXCEPTION` | Attestation progress. |
| **Decision** | `RETAIN`, `REVOKE`, `REDUCE`, `REPLACE`, `INVESTIGATE` | Reviewer conclusion on access. |
| **Remediation** | `NOT_REQUIRED`, `QUEUED`, `IN_PROGRESS`, `ACKNOWLEDGED`, `FAILED`, `UNKNOWN` | Technical execution progress. |
| **Verification** | `NOT_STARTED`, `PENDING`, `VERIFIED`, `NOT_MATCHED`, `UNVERIFIABLE` | Whether target converged to expected state. |
| **Risk exception** | `OPEN`, `ACCEPTED_TIME_BOUND`, `MITIGATED`, `RESOLVED`, `EXPIRED` | Open risk governance. |

These names are **a suggested model**, not a mandatory IAM/SCIM standard. Real systems may label them differently; preserve **the underlying meaning and cross-layer links**.

### 7.2. RETAIN Is Not Eternal

A **RETAIN** decision holds only for the evaluated **conditions, scope, role version, and timeframe**. Post-Mover, Leaver, contract end, or role-permission changes, re-evaluation is required. A Retain on an ownerless or data-poor role is low-quality attestation.

### 7.3. REVOKE Does Not Equal Revoked

~~~mermaid
flowchart TD
    A["Review item"] --> B{"Reviewer decision"}
    B -->|"RETAIN"| C["Check scope/expiry<br/>store attestation"]
    B -->|"REVOKE / REDUCE"| D["Create remediation task"]
    B -->|"INVESTIGATE"| E["Owned, time-bound exception"]
    D --> F["Send command to provider"]
    F --> G{"Readback and verify<br/>effective access"}
    G -->|"Matches"| H["VERIFIED + audit"]
    G -->|"Mismatch/unclear"| E
    E --> I["Mitigate / investigate / retry"]
    I --> G
~~~

**Never report “280 rights revoked” when there are 280 REVOKE/REDUCE decisions and only 210 VERIFIED tasks.** Report **actionable items, verified items, and remaining open items** separately.

## 8. Essential Report Types

### 8.1. Campaign Overview Report

Covers:

- In-scope population, coverage, excluded/unmapped items.
- Assigned reviewers, valid decisions, pending, and overdue.
- RETAIN/REVOKE/REDUCE/INVESTIGATE breakdown.
- Required, completed, failed, and unverified remediations.
- Critical risks: active Leaver access, privileged grants, SoD conflicts.
- Top problematic systems/owners with plans and deadlines.

### 8.2. Reviewer and Owner Report

Answers:

- Which reviewers hold overdue items?
- Do reviewers retain authority after manager changes?
- Any self-reviews or reviewer–beneficiary collisions?
- Which rights lack owners or triggered rerouting?
- Are decisions grounded in specific scopes/permissions?

Never use reviewer reports to broadcast sensitive HR details broadly. Enforce **need-to-know** and governance boundaries.

### 8.3. Application/Entitlement Report

Answers:

- Which apps lack accurate inventories?
- Which roles/groups lack owners or mappings?
- Which rights were granted directly outside IGA?
- Which roles accumulate high privileges or SoD conflicts?
- Which connectors lack readback or revocation support?

### 8.4. Privileged/SoD Report

Includes:

- Standing admins, eligible JIT roles, active privileged sessions.
- Machine accounts with elevated privileges and unclear owners.
- Escalation paths via role assumption, policy edits, or credentials.
- Open SoD conflicts, time-bound exceptions, and risk levels.
- Privileged revocation latency and proof.

### 8.5. JML and Residual Access Report

Highlights:

- **Joiner:** Accounts provisioned before Start date with premature active business roles.
- **Mover:** Legacy department/project rights awaiting removal.
- **Leaver:** Accounts, groups, API credentials, or sessions accepted past `effectiveAt`.
- **Rehire:** Legacy roles/approvals accidentally reactivated.

## 9. Key KPIs and Formula Definitions

### 9.1. Coverage and Review Metrics

| KPI | Suggested Formula | Interpretation |
|---|---|---|
| **Population coverage** | `campaignItems ÷ inScopeItems` | Share of mandatory items included in review? |
| **Decision completion** | `validDecidedItems ÷ assignedCampaignItems` | Share of assigned items with valid decisions? |
| **Overall decision coverage** | `validDecidedItems ÷ inScopeItems` | Share of total scope decided? |
| **Timely decision rate** | `decidedByDueAt ÷ itemsDueWithinPeriod` | Were decisions on time? |
| **Undecided overdue count** | Items lacking decision where `dueAt < reportAsOf` | Overdue backlog. |
| **Reviewer authority compliance** | `decisionsWithValidAuthority ÷ validDecisionsChecked` | Did authorized reviewers decide? |
| **Evidence completeness** | `itemsWithRequiredEvidence ÷ itemsRequiringEvidence` | Are decisions backed by auditable proof? |

Note: Never mix **review items**, **approval steps**, and **headcount**. One item passing two reviewers remains **one item** in the completion denominator unless explicitly named **approval-step completion**.

### 9.2. Remediation and Execution Metrics

| KPI | Suggested Formula | Interpretation |
|---|---|---|
| **Remediation required** | Decided REVOKE/REDUCE/REPLACE items needing target updates. | Technical work to finish. |
| **Verified remediation rate** | `verifiedRemediations ÷ requiredRemediations` | Share of updates verified? |
| **Open remediation count** | `requiredRemediations - verifiedRemediations` (adjusted for valid cancellations). | Open post-review work. |
| **Overdue remediation count** | Unverified tasks past `remediationDueAt`. | SLA-breaching exposure. |
| **Revocation latency** | `verifiedAt - effectiveAt` or `verifiedAt - decisionAt` (state starting point). | Time until excess right disappears. |
| **Failed/unknown provider actions** | FAILED/UNKNOWN actions by target and error. | Connector/target reliability gaps. |
| **Residual access count** | Invalid paths **confirmed still usable**. | Live exposure needing mitigation. |

**Open remediations do not equal failed retry attempts.** One task retrying ten times remains **one revocation obligation** with ten attempt logs. Aggregate at the item/task level.

### 9.3. Governance Quality Metrics

| KPI | How to Measure | Note |
|---|---|---|
| **Ownerless entitlements** | Rights/roles lacking valid business/app owners. | Separate departed owners from never-assigned owners. |
| **Orphan accounts** | Accounts lacking verified Person/Engagement or workload/owner links. | Never guess from email/name. |
| **Excess privileged entitlements** | High privileges beyond expected/approved scope. | Include indirect grants. |
| **SoD violations** | Unresolved conflicting entitlements or transactions. | Separate SSD, DSD, and valid exceptions. |
| **Expired assignments active** | Rights past `expiresAt` still ACTIVE on targets. | Prioritize by risk tier. |
| **JML residual access** | Rights persisting past Mover/Leaver `effectiveAt` in scope. | Never restrict to IdP groups. |
| **Unverifiable targets** | Apps/roles/paths lacking effective-access checks. | Never lump into VERIFIED. |

### 9.4. Zero Denominators

When zero remediations are required, **never divide 0/0 into 100%**. Report **N/A (none required)** with count 0; equally avoid showing 0% as failure. In trend charts, note periods where KPIs did not apply.

## 10. Separating Three Meanings of “Completed”

Display these three indicators side by side:

~~~text
Review decision completed?  → did the reviewer record a valid decision?
Remediation completed?      → was the entitlement update executed?
Access state verified?      → does live target access match expected state?
~~~

A RETAIN item needs no remediation yet still requires **justification and scope compliance**. A REVOKE needs remediation yet may remain unverified. INVESTIGATE or exception items must never count as **validly retained** while evidence is missing.

### 10.1. Truth Table

| Review | Remediation | Verification | How to Report |
|---|---|---|---|
| Valid RETAIN | NOT_REQUIRED | Rights/conditions checked per policy | Certified retained for cycle. |
| REVOKE | QUEUED | NOT_STARTED | Revoke decided, **not yet revoked**. |
| REVOKE | ACKNOWLEDGED | PENDING | Provider acked, **unverified**. |
| REVOKE | COMPLETED | VERIFIED | Verified revoked within scope. |
| REDUCE | PARTIAL/FAILED | NOT_MATCHED | Old access may remain; track exception. |
| INVESTIGATE | NOT_REQUIRED | UNVERIFIABLE | Lacks justified final decision. |
| Accepted EXCEPTION | MITIGATION_ACTIVE | NOT_MATCHED | Temporarily accepted risk, **not revoked**. |

## 11. Analyzing Deadlines, SLAs, and Aging

Effective reports show not only open counts, but **where delays occur**.

### 11.1. Aging Buckets

Example aging buckets past due:

| Bucket | Example Condition | Action |
|---|---|---|
| **Not yet due** | `reportAsOf <= dueAt` | Routine monitoring. |
| **1–2 days overdue** | `0 < overdueDays <= 2` | Remind owner, prioritize fix. |
| **3–7 days overdue** | `2 < overdueDays <= 7` | Escalate per policy. |
| **Over 7 days overdue** | `overdueDays > 7` | Risk review and executive handling. |

These 1–2 / 3–7 day bands are **examples**, not fixed rules. Privileged Leavers require far faster policy response than low-risk rights.

### 11.2. Separating Review SLAs from Revoke SLAs

| SLA | Start Clock | End Clock |
|---|---|---|
| **Reviewer decision SLA** | `assignedAt` or `campaignStartAt` per policy. | Valid `decisionAt`. |
| **Remediation SLA** | `decisionAt` or `effectiveAt` per policy. | `verifiedAt` at target. |
| **Leaver revocation SLA** | Authoritative termination `effectiveAt`. | Effective access blocked and verified in scope. |
| **Exception resolution SLA** | Exception/risk discovery date. | Verified resolution. |

If a Leaver takes effect at 17:00 and the reviewer clicks Revoke at 18:00, measuring from 18:00 **hides one hour of residual exposure**. Anchor clocks to the risk question being asked.

## 12. Reviewer, Attestation, and Decision Quality Reporting

A decision counts as **valid** only if:

1. Reviewer is an **authenticated subject** authorized for the role/tenant/scope.
2. No **self-review, conflict of interest, or invalid delegation** occurred per policy.
3. Decision binds to exact `reviewItemId`, entitlement, and request/campaign version.
4. Reviewer saw duties, role permissions, scope, owner, expiry, and risk.
5. Decision timestamp fell within validity rules after checking required JML state.
6. RETAIN/EXCEPTION decisions carry **rationale and evidence** matching risk tier.
7. If the reviewer subsequently Mover/Leavered, authority was revalidated.

### 12.1. Not All Approvals Are Independent

One person with a standard account and an admin account might approve via the second account; **two account IDs are not two independent people**. SoD reports must resolve to **canonical subject/Person** and check service-account/delegate control.

### 12.2. Weak Quality Signals

- Mass RETAIN without viewing role/permission details.
- Reviewers outside authorized owner domains.
- Approvals recorded after requester/beneficiary became a Leaver.
- High-risk items lacking rationales or expiries.
- Reviews routed to departed personnel.
- Role groups hitting ~100% RETAIN across cycles while permissions keep expanding.

These signals **trigger investigation**, not automatic accusations of fraud. Pair them with sampling and role-catalog audits.

## 13. SoD and Privileged Access in Reports

For high-risk entitlements, add columns for:

- **Privileged category:** Identity admin, secret manager, production operator, data export, policy editor.
- **Standing vs. JIT eligible vs. JIT active:** Separate standing rights from activation potential.
- **Privilege escalation path:** Self-granting roles, assuming roles, managing credentials.
- **SoD rule IDs:** SSD/DSD/procedural conflicts, scope, exceptions.
- **Session/credential controls:** MFA, PAM, session logging, token age, rotation metadata.
- **Independent reviewer:** Valid risk owner without self-review.
- **Expected revocation window:** Priority upon owner departure.

### 13.1. Why “0 Admin Accounts” Can Mislead

Filtering solely for role names containing `admin` misses:

- Principals able to **self-grant admin**.
- Subjects able to **assume roles** via trust policies.
- Accounts reading **another admin’s secrets/tokens**.
- Permissions editing SSO, MFA, audits, or role mappings.
- Nested groups granting administrative power.
- Local roles invisible in the IdP.

Privileged reports must model **effective permissions and escalation paths**, not keyword filters.

## 14. Joiner–Mover–Leaver and Residual Access Reporting

### 14.1. Joiner

Reports should surface:

- Pre-provisioned accounts with **Start date in the future** holding active business roles prematurely.
- New hires holding non-birthright roles lacking approval.
- Uncertain identity mappings, duplicate accounts, app-local privileges.
- SCIM/IdP success while apps still lack required Day-1 rights.

**Do not treat every pre-provisioned account as a defect.** Compare against policy and real usage, especially approved preboarding roles.

### 14.2. Mover

A Mover creates two duties:

1. **Grant** valid new rights for the new department/role.
2. **Revoke** obsolete rights, including direct roles, groups, delegations, and related tokens/sessions.

Reports must display **expected-before, expected-after, actual-after, `effectiveAt`**. If app A added new access while app B kept old access, overall status must never be **FULLY_VERIFIED**.

### 14.3. Leaver

Specify:

- **Person/Engagement** and authoritative termination timestamp.
- IdP/directory account, app-local account, SCIM User active state.
- Groups, roles, PAM/JIT eligibility, delegated grants.
- API keys/PATs, sessions, refresh/access tokens, standalone credentials where applicable.
- Enforcement-point checks performed and unobserved paths.

A `disabled` IdP account does not prove **local passwords, API keys, or sessions died**. For confirmed residual access, report **severity, window, target, owner, remediation, and status**.

### 14.4. Rehire

Returning personnel may link to the same Person with proof, yet **new Engagements** require fresh evaluation. Reports must flag legacy roles, approvals, or credentials auto-restored inappropriately.

## 15. Non-Human Identities in Access Review Reports

Service accounts, workload identities, OAuth clients, and pipeline principals hold high privileges outside HRIS Employee campaigns.

| Field | Relevance to Non-Human Review |
|---|---|
| **principalId / workloadId** | Identifies exact machine identity. |
| **ownerTeam / technicalOwner** | Who certifies permissions? |
| **purpose / consumer** | Which job, service, or pipeline uses it? |
| **environment / tenant** | Production, staging, development scope. |
| **permissionSet / resourceScope** | Exact actions/resources needed. |
| **credential type / expiry** | Managed identity, federation, cert, secret, PAT... |
| **lastUsed / monitoring coverage** | Completeness of usage telemetry. |
| **decommission state** | Active, transferring owner, or retired? |
| **reviewDecision / verifier** | Who kept/narrowed/revoked and where verified? |

### 15.1. “Owner Is a Leaver” Requires Investigation

If a creator engineer left, the workload may remain vital yet needs **ownership transfer**. Never blindly delete running production principals, and never leave a Leaver’s personal PAT powering a job. Reports should track **migration to workload identities and scope reduction**.

### 15.2. Credentials Differ from User-Role Review Items

An API key scopes access differently from a User role. If reported alongside user-role assignments, clarify **item keys and double-counting risk**. Separate credential review programs are fine, provided **outcomes and uncovered risks roll up into consolidated reporting**.

## 16. Classifying Findings: Missing, Excess, and Unknown Access

Not every finding is an access-denial bug. Classify findings so teams know whether to **provision, revoke, or investigate**.

| Finding Type | Example | Impact | Action |
|---|---|---|---|
| **Excess entitlement** | Finance user retains Sales Editor post-Mover. | Privilege creep, out-of-duty access. | Revoke old right, verify API/app. |
| **Missing approved entitlement** | Approved Joiner lacks SaaS Reader role. | Legitimate work blocked. | Fix provisioning, grant scoped access. |
| **Unauthorized direct grant** | Admin grants app access outside IGA. | Bypasses review/approval. | Verify owner/basis, handle per policy. |
| **Orphan account** | Local account unlinked to Person/workload. | Unclear owner and privileges. | Investigate mapping; contain by risk. |
| **Expired entitlement active** | Project right past expiry remains ACTIVE. | Residual access past approved window. | Revoke and fix TTL enforcement. |
| **SoD conflict** | Same person creates vendors and approves payments in scope. | Fraud/governance exposure. | Resolve SSD/DSD or govern exception. |
| **Unverifiable entitlement** | App lacks role-read or session-check APIs. | Cannot verify live access. | Log data gap, compensating controls, owner. |
| **Residual access confirmed** | API accepts Leaver’s token. | Observed active exposure. | Prioritize fix and investigate exposure window. |
| **Reviewer authority invalid** | Former manager approves post-Mover. | Unauthorized decision. | Invalidate/re-review via live authority. |
| **Role definition drift** | Reader role gained export permission. | Older assignments exceed reviewer intent. | Version role and re-certify as needed. |

### 16.1. Distinguishing Confirmed from Suspected

No usage log **does not mean revoked**; a SCIM timeout **does not prove** access stayed; an ownerless directory account **is not automatically** malicious.

Use explicit evidence tiers:

~~~text
CONFIRMED_RESIDUAL   = verified invalid access remains usable
CONFIRMED_REVOKED    = verified target access no longer works
POTENTIAL_DRIFT      = source/target mismatch; live access unchecked
UNKNOWN              = insufficient data to conclude
NOT_IN_SCOPE         = excluded per documented rule
~~~

Each state needs **definitions and proof**, avoiding merging “unknown” into “no issues.”

## 17. Exceptions and Time-Bound Accepted Risks

Reviews do not end when UI campaigns close. Unresolved issues stay tracked in an **exception register**.

### 17.1. Minimum Exception Metadata

| Field | Content to Store |
|---|---|
| **exceptionId / findingId** | Persistent ID across report runs. |
| **relatedReviewItemIds** | Linked rights/accounts. |
| **exceptionType / severity** | SoD, orphan, failed revoke, unknown access... |
| **riskOwner** | Authorized risk handler/acceptor. |
| **businessJustification** | Why remediation failed or access remains needed? |
| **compensatingControls** | Monitoring, narrowed scope, feature locks, session controls... |
| **firstObservedAt / effectiveAt** | Discovery and risk-onset timestamps. |
| **dueAt / exceptionExpiresAt** | Remediation due date and risk-acceptance expiry. |
| **approvalRef / policyVersion** | Policy basis permitting exception. |
| **verificationEvidence** | Proof access was eventually blocked/fixed. |
| **status** | OPEN, MITIGATED, ACCEPTED_TIME_BOUND, RESOLVED, EXPIRED. |

### 17.2. Never Count Exceptions as Safe Access

If a SaaS app cannot revoke tokens immediately, the enterprise might accept a **bounded residual window** after risk assessment. Reports must still preserve:

- Required Leaver/revocation timestamp.
- Deadline and unblocked access paths.
- Independent exception approver.
- Compensating controls and monitoring outcomes.
- Re-evaluation date.

**“Accepted risk” is not “Remediation verified.”** Display both separately without letting them cancel out in KPIs.

## 18. Designing the Reporting Data Model

Clean reporting schemas **separate entities and events** to prevent overwriting history:

| Entity/Collection | Representative Fields | Relationships |
|---|---|---|
| **Campaign** | `campaignId`, scope, `policyVersion`, `snapshotAt`, `dueAt`. | Has many `ReviewItem`s. |
| **ReviewItem** | `reviewItemId`, `principalId`, `entitlementId`, scope, owner. | Has one or more `DecisionEvent`s. |
| **IdentityLink** | `subjectId`, `personId`, `engagementId`, `accountId` or `workloadId`. | Correlates subjects to accounts. |
| **GrantPath** | `grantPathId`, source, `parentGroup`, role, target. | Explains direct/inherited paths. |
| **DecisionEvent** | `decisionId`, `reviewerId`, `requestVersion`, decision, `decisionAt`. | Audit log of decision edits. |
| **RemediationTask** | `taskId`, action, target, `requiredAt`, `dueAt`, state. | One item may require multiple target ops. |
| **ProviderAttempt** | `attemptId`, HTTP/result, `requestId`, timestamp. | Retries never duplicate obligations. |
| **VerificationEvidence** | `evidenceId`, `checkedAt`, `observedState`, method. | Proves target outcome. |
| **RiskException** | `exceptionId`, severity, owner, `dueAt`, status. | Tracked until closed. |
| **ReportSnapshot** | `reportId`, `asOf`, `denominatorVersion`, `sourceVersions`. | Reproduces published numbers. |

### 18.1. Sample Review Item Record

~~~json
{
  "reviewItemId": "ar-item-01042",
  "campaignId": "ar-2026-q4",
  "snapshotAt": "2026-11-20T10:00:00+07:00",
  "principalType": "HUMAN",
  "subjectId": "person-1042",
  "engagementId": "EMP-5812",
  "targetSystemId": "finance-saas",
  "targetAccountId": "app-user-8802",
  "entitlementId": "sales-report-exporter",
  "resourceScope": "tenant-a/sales",
  "grantSource": "APP_LOCAL_DIRECT",
  "riskTier": "HIGH",
  "reviewerSubjectId": "person-2088",
  "reviewDecision": "REVOKE",
  "decisionAt": "2026-11-18T09:00:00+07:00",
  "remediationState": "ACKNOWLEDGED",
  "verificationState": "NOT_MATCHED",
  "exceptionId": "ar-exception-0074",
  "ownerTeam": "identity-operations",
  "lastEvidenceAt": "2026-11-20T09:45:00+07:00"
}
~~~

IDs and numbers are **fictional**; this JSON is an **illustrative reporting schema**, not a SCIM/OIDC/IGA standard. `ACKNOWLEDGED` paired with `NOT_MATCHED` means **the provider accepted the call, yet live access remains wrong**.

### 18.2. Audit Correlation Keys

A clean lineage path flows:

~~~text
HRIS event / source version
    → subjectId + engagementId
    → targetAccountId
    → entitlementId + resourceScope
    → reviewItemId
    → decisionId + reviewer + policyVersion
    → remediationTaskId
    → providerRequestId + attempts
    → verificationEvidenceId
    → exceptionId if unresolved
~~~

Never join access solely by **email** or **`displayName`**. Two employment stints of one person or two tenants sharing a username do not share valid access.

## 19. Pseudocode for Deduplicated KPI Aggregation

### 19.1. Conceptual Pipeline

~~~text
buildAccessReviewReport(campaignId, asOf):
    scope = loadApprovedCampaignScope(campaignId)
    inScopeItems = reconstructRequiredPopulation(scope, asOf)
    campaignItems = loadCampaignItems(campaignId, asOf)

    validateStableItemKeysAndSourceIdentityMapping(inScopeItems)
    recordOutOfCampaignAndUnmappedItems(inScopeItems, campaignItems)

    for item in campaignItems:
        decision = getLatestValidAuthorizedDecision(item, asOf)
        if decision is missing:
            markPending(item)
            continue

        attachDecisionAndEvidence(item, decision)
        if decision.requiresRemediation:
            tasks = getAuthorizedRemediationObligations(item, decision)
            attachProviderAttemptsWithoutDuplicatingTasks(tasks)
            attachLatestTargetVerificationForAllRequiredPaths(tasks)

        evaluateJmlSoDPrivilegeAndResidualAccess(item, asOf)

    metrics = computeSeparateCoverageDecisionAndVerificationRates()
    reportExceptionsWithOwnerDueAtAndRisk(metrics)
    recordDataFreshnessAndUnverifiablePaths(metrics)
    publishVersionedSnapshotWithAuditReferences(metrics)
~~~

This pseudocode shows **reporting pipeline responsibilities**, not executable code. Production pipelines must specify rules for **canceled decisions, split/merged items, duplicate grant paths, and late-arriving data**.

### 19.2. Aggregation SQL Example

Assume the warehouse stores **one row per `reviewItemId`** in `review_items` with normalized flags. This PostgreSQL-style query illustrates **keeping denominators consistent**, not a turnkey schema:

~~~sql
-- Example only; do not run in production without normalized data.
WITH population AS (
    SELECT
        review_item_id,
        in_scope,
        in_campaign,
        assigned_reviewer,
        valid_decision,
        remediation_required,
        remediation_verified
    FROM review_items
    WHERE campaign_id = :campaign_id
      AND report_as_of = :as_of
)
SELECT
    COUNT(*) FILTER (WHERE in_scope) AS total_in_scope,
    COUNT(*) FILTER (WHERE in_scope AND in_campaign) AS in_campaign,
    COUNT(*) FILTER (
        WHERE in_scope AND in_campaign AND valid_decision
    ) AS valid_decisions,
    COUNT(*) FILTER (
        WHERE in_scope AND in_campaign AND remediation_required
    ) AS required_remediations,
    COUNT(*) FILTER (
        WHERE in_scope AND in_campaign
          AND remediation_required AND remediation_verified
    ) AS verified_remediations
FROM population;
~~~

**Mandatory prerequisite:** The input table must actually contain **all in-scope items**, including those missed by the campaign. If it holds only campaign items, `COUNT(*) WHERE in_scope` **cannot detect 60 dropped items**. Build `in_scope` from an independent policy-driven source and verify unique keys before computing ratios.

### 19.3. Data Invariants

~~~text
0 <= validDecisions <= assignedCampaignItems <= inScopeItems
0 <= verifiedRemediations <= requiredRemediations
0 <= confirmedResidual <= openOrAtRiskItems

decisionRetain + decisionRevoke + decisionReduce
    + decisionReplace + decisionOtherFinal
    == validDecisions

remediationVerified must NOT be TRUE without valid evidence
reviewerSubjectId must hold authority at decisionAt
reportAsOf and sourceVersion must appear in every snapshot
~~~

These rules suit a **normalized item/obligation model**. If an item spawns multiple remediation tasks, choose one consistent **unit of measurement** before applying the second invariant rather than mixing items with tasks.

## 20. Hands-On Example: Reporting a Fictional Campaign

Suppose an organization aggregates access reviews on **20/11/2026 at 10:00 (Asia/Ho_Chi_Minh)** covering policy-defined roles across 12 applications. All numbers are **completely fictional** to illustrate reading reports.

### 20.1. Summary Dataset

| Metric | Fictional Value | Interpretation |
| --- | ---: | --- |
| **In-scope review items** | 1,200 | Total rights/assignments requiring review per definition. |
| **Items actually in campaign** | 1,140 | 60 items missing from campaign. |
| **Items with valid decisions** | 1,000 | 140 in-campaign items still pending. |
| **RETAIN** | 720 | Retained after checking justification. |
| **REVOKE** | 190 | Marked for revocation. |
| **REDUCE_SCOPE** | 90 | Marked for scope reduction. |
| **Remediation obligations needing verification** | 280 | 190 revokes + 90 reductions, assuming 1 obligation per item. |
| **Remediation verified** | 210 | Target state converged. |
| **Remediation unverified** | 70 | Includes pending, failed, or unknown. |
| **Remediation past SLA** | 40 | Subset of the 70 unverified items. |
| **Confirmed residual access** | 7 | Subset of unresolved items; risk-prioritized. |

All counts measure **review items/obligations**—not headcount or HTTP requests.

### 20.2. Computing KPIs and Sound Conclusions

~~~text
Coverage:
    1,140 / 1,200 = 95.00%

In-campaign decision completion:
    1,000 / 1,140 = 87.72%

Full-population decision coverage:
    1,000 / 1,200 = 83.33%

In-campaign pending decisions:
    1,140 - 1,000 = 140 items

Population items lacking decisions:
    1,200 - 1,000 = 200 items
    = 140 pending + 60 uncovered by campaign

Verified remediation rate:
    210 / 280 = 75.00%

Open remediation obligations:
    280 - 210 = 70 items

Overdue share of open remediations:
    40 / 70 = 57.14%  (supplemental ratio; does not replace verified rate)
~~~

**Flawed conclusion:** “Campaign is 87.72% complete with minimal remaining risk.”

**Evidence-based conclusion:** “95% of the population entered the campaign; 83.33% of total population has decisions; 75% of required updates are verified. 60 items remain uncovered, 140 await decisions, 70 obligations lack verification (40 past SLA), and 7 residual access paths are confirmed live. Prioritize remediation by severity and owner.”

### 20.3. Review Deadlines Differ from Remediation Deadlines

In this example, campaign due date might be **30/11/2026**. Thus, the 140 undecided items on 20/11 are **not yet overdue**. Yet 40 remediation obligations **are already past their own SLAs** measured from earlier decisions. Never assume all pending items are overdue or that remediations can wait until `campaignDueAt`.

## 21. Reusable Executive Summary Template

Executive summaries should be concise without sacrificing accuracy.

### 21.1. Report Structure

~~~text
ACCESS REVIEW – EXECUTIVE SUMMARY
Campaign: ar-2026-q4
As-of: 2026-11-20 10:00 +07:00
Scope: 12 apps, human roles per policy; non-human reviews reported separately

1. SCOPE
   In scope: 1,200      In campaign: 1,140      Coverage: 95%
   Gap: 60 items omitted from campaign

2. DECISIONS
   Valid decisions: 1,000 / 1,200 = 83.33% of total population
   Retain: 720          Revoke: 190             Reduce: 90
   Pending in campaign: 140

3. REMEDIATION
   Required: 280        Verified: 210           Open: 70
   Verified rate: 75%   Overdue: 40

4. NOTABLE RISKS
   Confirmed residual access: 7
   Uncovered population: 60
   High-risk ownerless / SoD: presented per verified figures

5. ACTIONS
   Prioritize 7 residual paths by severity and response policy
   Investigate 60 uncovered items and assign reviewers
   Assign owners and deadlines for 70 open remediations
   Fix connector/data errors and re-verify at applications

6. LIMITATIONS
   Non-human identities excluded from above denominator.
   Unverifiable paths reported separately.
~~~

**Purely fictional example** using section 20 figures, not real enterprise data. Where evidence is missing, write **“data unavailable”**—never substitute zero.

### 21.2. Action-Oriented Risk Phrasing

Instead of “App has 12 alerts,” write:

> Among 12 findings, 3 administrative privileges await revocation verification. The application owner owns remediation before the agreed internal deadline; unverified access paths remain tracked in the exception register.

Strong executive summaries always pair **risk severity, owner, deadline, and verification confidence**.

## 22. Detailed Operational Report Template

IAM operations need item-level **drill-down**, not charts alone.

| Item ID | Target/Scope | Decision | Remediation | Verification | Risk/Owner |
| --- | --- | --- | --- | --- | --- |
| AR-101 | finance-saas / tenant-a | REVOKE | SCIM sent | NOT_MATCHED | HIGH / IAM Ops |
| AR-102 | cloud-prod / project-p | REDUCE | Completed | VERIFIED | CRITICAL / Cloud Owner |
| AR-103 | directory / support | RETAIN | Not required | REVIEW_ATTESTED | LOW / Service Owner |
| AR-104 | app-sales / project-k | INVESTIGATE | Not started | UNKNOWN | HIGH / App Owner |
| AR-105 | PAM / privileged account | REVOKE | Failed | NOT_VERIFIED | CRITICAL / PAM Ops |

Rows illustrate structure, not real data. **`REVIEW_ATTESTED`** means a reviewer certified keeping access per policy; never substitute that label for **`ACCESS_VERIFIED`** when policy demands live target checks.

### 22.1. Item Detail View

Should display:

1. **Source and identity:** Person/Engagement or workload/owner, target account.
2. **Permissions:** Roles, inherited rights, grant paths, resource scope.
3. **Reviewer evidence:** Snapshot, permission descriptions, approval/review history.
4. **Decision:** Reviewer, authority, rationale, version, `decisionAt`.
5. **SoD/risk:** Conflicts, privileges, sessions/tokens, exceptions.
6. **Remediation:** Target-by-target technical commands and responses.
7. **Verification:** Readback method, `observedAt`, remaining vs. blocked access.
8. **Owner/SLA:** Handler, due date, update log.

Support filtering by **application, severity, owner, status, and exception age**, auditing report views/exports containing sensitive entitlement metadata.

## 23. Audit Evidence: What Can Be Proven and What Are the Limits?

Audit-grade reports require **completeness, accuracy, consistency, and reproducibility**.

### 23.1. Recommended Evidence Package

| Evidence | Proves | Does Not Prove Alone |
|---|---|---|
| **Campaign scope & policy version** | What the enterprise intended to review. | Every object was actually discovered. |
| **Source extraction + timestamp** | What data was pulled from providers. | Access stayed unchanged post-snapshot. |
| **Identity correlation evidence** | Accounts linked to exact subjects/workloads. | Reviewer held authority (checked separately). |
| **Reviewer decision log** | Who decided, when, on which item. | Provider executed revocation. |
| **SoD/approval policy result** | Conflicts evaluated per specific rules. | Every indirect access path was observed. |
| **Connector request/response** | What command was sent and returned. | Target resource ceased honoring access. |
| **Target readback** | User/role/group state at target. | Tokens/sessions or alternate paths disappeared. |
| **Authorized access verification** | Specific execution path allowed/denied. | Untested alternate paths were checked. |
| **Exception approval & closure** | How open risks were governed. | Risk disappeared prior to verification. |

### 23.2. Evidence Lineage

A **REVOKE** decision needs a traceable chain:

~~~text
reviewItemId
  → decisionId / reviewerSubjectId / decisionAt
  → policyVersion / entitlement scope
  → remediationTaskId
  → providerRequestId / response / retry attempts
  → targetReadbackEvidenceId
  → verifiedAt / effectiveAccessResult
  → exceptionId if unresolved
~~~

If any link breaks, **flag an evidence gap** and restrict claims strictly to what remains provable.

### 23.3. Never Store Raw Secrets

Exclude from reports, exports, and audit logs:

- Passwords, MFA/OTP codes, session cookies.
- Raw OAuth access/refresh tokens, API keys, PATs, client secrets.
- Private keys, key material, or full SAML/OIDC assertions.
- HR records beyond control requirements.

Retain only **reference IDs, sources/versions, statuses, timestamps, and outcomes** needed for traceability. Enforce access controls, encryption, integrity protection, retention, and export approvals.

## 24. Period-over-Period Trends: How to Compare Fairly

Trend charts mislead when underlying populations shift.

Example:

~~~text
Q3: 800 review items, 20 excess permissions.
Q4: 1,200 review items, 25 excess permissions.

Finding count rose 20 → 25.
Yet finding rate per item:
    Q3 = 20 / 800 = 2.50%
    Q4 = 25 / 1,200 ≈ 2.08%
~~~

Rising finding counts do not necessarily mean security worsened: **coverage may have grown**. Conversely, dropping counts can stem from broken inventories or excluded high-risk systems.

### 24.1. Factors to Normalize

- Population: app count, tenants, accounts, roles, principal types.
- Risk tiers: admin vs. routine access.
- Review item granularity: subject-role-scope vs. grant path.
- Outcome definitions: decisions vs. verified remediations.
- Thresholds/SLAs: mid-year policy changes.
- Target readback capabilities: better or worse visibility in new providers.
- Reporting timing: mid-cycle vs. post-close snapshots are not directly comparable.

Strong trend reports show **absolute counts, denominators, coverage, and scope changes** together.

### 24.2. Priority Charts

- Coverage and full-population decision completion over time.
- Open/overdue remediations by owner, app, and risk tier.
- Revocation latency p50/p95 where sample sizes permit.
- SoD conflicts and excess privileged grants by discovery source.
- Confirmed residual access by JML event and target.
- Unverifiable systems and ownerless entitlements over time.

Never color a KPI “green” just for improving if **critical unrevoked access still breaches approved thresholds**.

## 25. Case Study: A Mover Report Hiding Stale Access

**Fictional context:** An enterprise runs HRIS, IGA, IdP, and a customer SaaS. Employee Binh transfers from **Sales** to **Finance** at 08:00 on 01/12.

| Fictional Timestamp | Observed Fact | What Reporting Must Record |
| --- | --- | --- |
| **30/11 16:00** | HRIS announces Mover effective 01/12 08:00. | Source event/version and expected state. |
| **01/12 08:00** | IGA computes Finance Reader and drops Sales Editor. | Two obligations: new grant and old revoke. |
| **01/12 08:02** | IdP drops Sales group, adds Finance group. | Accurate group state in IdP. |
| **01/12 08:04** | SCIM User/Group update returns 204. | Connector ACKNOWLEDGED; not full verification. |
| **01/12 08:05** | SaaS retains direct local Sales Editor role. | Excess entitlement, Mover drift. |
| **01/12 08:07** | Authorized probe sees Sales export API still accepts calls. | Confirmed residual access; severity by data sensitivity. |
| **01/12 08:10** | App owner removes direct role; clears stale sessions. | Remediation action and owner. |
| **01/12 08:12** | API denies Sales export; Finance Reader works. | VERIFIED within scope with evidence. |

### 25.1. Reporting Before and After Reconciliation

**Before:** Dashboard showed `SCIM success=100%`, `Mover completed=true`.

**Properly designed reporting:** Shows **IdP/SCIM provisioning succeeded**, yet **Mover access verification failed** from 08:05 to 08:12. The report documents **the detected and remediated residual-access window**, rather than rewriting history as “always safe.”

### 25.2. Improvement Actions

Ingest **direct app roles** into inventory, add post-Mover live entitlement probes, verify stale sessions/tokens, and alert when expected-vs-actual diverges past SLA.

## 26. Case Study: A Leaver Report with Incomplete Data

**Fictional context:** Employee Mai resigns at 17:00. IdP disables; SCIM on app A succeeds; app B returns 503; system C lacks a session-read API.

| Target | Initial Result | Honest Reporting Status |
| --- | --- | --- |
| **IdP** | Account disabled. | Confirmed new IdP sign-ins blocked. |
| **SaaS A** | SCIM User `active=false`; local roles rechecked. | Account/roles verified within checked scope. |
| **SaaS B** | SCIM 503; live access unclear. | FAILED/UNKNOWN; owned exception with mitigation. |
| **App C** | No API to inspect stale sessions. | UNVERIFIABLE SESSION PATH; never assume dead. |
| **Personal PAT** | Issuer reports unrevoked token. | Credential residual risk requiring revoke/rotate per policy. |

### 26.1. How to Write the Executive Summary

**Bad:** “Leaver successfully deprovisioned because IdP is disabled.”

**Good:** “New IdP sign-ins blocked and SaaS A verified. SaaS B unverified due to provider errors, App C sessions unobservable, and PAT revocation pending. Open items carry owners, SLAs, and mitigations.”

### 26.2. Post-Remediation Updates

Record **`verifiedAt`, source evidence, and exact time effective access ceased** while preserving the incident window. Overwriting the timeline to show VERIFIED from 17:00 hides real exposure and breaks Leaver SLA tracking.

## 27. Security, Privacy, and Access Control for Reports

Access review reports reveal **who is an admin, where privileges reside, which tenants hold sensitive data, and which groups grant access**. Treat reports as sensitive data, not public internal files.

### 27.1. Protection Principles

1. **Role-based report access:** Executives view summaries, owners view owned systems, IAM/Security view detailed drill-downs, auditors access per engagement.
2. **Data minimization:** Include facts needed for decisions; strip HR dossiers and raw credentials.
3. **Pseudonymization:** Use stable IDs and reference links in broad reports where suitable.
4. **Tenant isolation:** Queries and exports must never leak cross-tenant accounts/rights.
5. **Integrity/audit:** Log decision edits, metric adjustments, exports, and sensitive reads.
6. **Retention:** Keep evidence per policy/law with scheduled deletion at expiry.
7. **Secure distribution:** Avoid emailing raw admin/PII lists without adequate protections.
8. **Least privilege for reporting services:** Pipelines read only required scopes without broad write/admin tokens.

### 27.2. Caution with CSV/XLSX Exports

Treat app- or user-supplied strings in spreadsheets as **untrusted data**. Values starting with formula triggers (`=`, `+`, `-`, `@`) can cause **formula injection** when opened. Use safe export escaping, explicit cell types, and prevent formula execution.

Never include raw JWTs, access tokens, or passwords in CSVs “to make reconciliation easier.”

## 28. Pre-Release Report Quality Checks

Every report should pass a **data quality gate**, distinct from this lesson’s content QA.

### 28.1. Structural Checks

- Unique `reviewItemId` within scope/version.
- Non-null `campaignId`, `snapshotAt`, and `reportAsOf`.
- Statuses belong to defined enums.
- `verifiedAt` never precedes the corresponding action unless explained backdated evidence exists.
- Reviewers, roles, principals, and resources match tenant boundaries.
- No item simultaneously shows final **REVOKE** and **RETAIN** in the same version without a superseding event.

### 28.2. Completeness Checks

- Reconcile authoritative population against inventory/assigned items.
- Reconcile connected apps against the mandatory app catalog.
- Confirm privileged and non-human identities sit in scope or in named compensating campaigns.
- Include direct local grants and group/role inheritance.
- Surface unknown/unmapped items rather than dropping them from denominators.
- Ensure attempts/retries do not inflate reviewer or remediation counts.

### 28.3. Consistency Checks

Example assertions:

~~~text
count(valid_decision) <= count(assigned_campaign_item)
count(assigned_campaign_item) <= count(in_scope_item)

count(RETAIN) + count(REVOKE) + count(REDUCE)
    + count(REPLACE) + count(OTHER_FINAL)
    == count(valid_decision)

count(verified_remediation) <= count(required_remediation)

count(open_remediation) + count(verified_remediation)
    == count(required_remediation)   // at identical obligation granularity

every(REVOKED_VERIFIED) has valid verificationEvidenceId
every(accepted_exception) has owner + authority + expiresAt
every(critical_unverified_item) has owner + dueAt + mitigation
~~~

These invariants assume normalized items/obligations without mid-cycle cancellations. Explicitly document rules for **superseded items, split/merged records, and scope changes**.

### 28.4. Freshness Checks

If `reportAsOf` is 10:00 while SCIM inventory dates from 08:00 yesterday, never label everything **current**. Provide:

- Per-source `sourceObservedAt`.
- Alerts when exceeding risk-tiered freshness thresholds.
- Indicators for uningested recent events.
- Safeguards against claiming “zero residual access” on stale data.

## 29. Operating Model: Who Owns Reports and Who Acts on Outcomes?

| Role | Responsibility |
|---|---|
| **IAM governance owner** | Defines populations, metrics, campaign policies, and report sign-off. |
| **IGA/Review program owner** | Coordinates campaigns, reviewers, deadlines, and evidence. |
| **HR/lifecycle owner** | Ensures accurate, effective Person/Engagement/Start/End states. |
| **Application/data owner** | Defines entitlement meanings, approves/revokes, evaluates data risk. |
| **IAM/IT operations** | Fixes connectors, roles/groups, and verifies targets. |
| **PAM/cloud/security owner** | Handles privileges, SoD, tokens/sessions, and high risks. |
| **Data/reporting engineer** | Normalizes sources, builds pipelines, lineage, and data checks. |
| **Risk/exception owner** | Accepts or drives closure of authorized exceptions. |
| **Internal audit** | Tests reliability and evidence without replacing owner decisions. |

### 29.1. Suggested Operating Loop

~~~mermaid
flowchart TD
    A["Lock scope & population"] --> B["Collect inventory, normalize<br/>IDs + risk + owners"]
    B --> C["Freeze campaign snapshot<br/>and assign reviewers"]
    C --> D["Track decisions<br/>authority + overdue"]
    D --> E["Execute revoke/reduce<br/>per application"]
    E --> F["Read back / verify<br/>effective permissions"]
    F --> G["Report KPIs + data gaps<br/>exceptions + owners/SLAs"]
    G --> H["Management review<br/>follow-up actions"]
    H --> I["Reconcile until closed"]
    I --> G
~~~

When a campaign closes, **exception follow-up continues** until target access is remediated or risk is governed per policy. Never treat **campaign close** as the end of IAM accountability.

## 30. Common Reporting Mistakes

| Mistake | Why Dangerous | Fix |
|---|---|---|
| **Reporting only % Approve/Reject clicks** | Hides unexecuted revocations. | Separate decision, remediation, verification. |
| **Using only in-campaign items as population** | Hides omitted systems/principals. | Reconstruct in-scope population independently. |
| **Counting approver steps as entitlements** | Artificially inflates KPIs. | Use stable `reviewItemId` and clear units. |
| **Reporting SCIM 204 as access revoked** | Local roles/sessions/tokens persist. | Read back and verify effective access. |
| **Omitting `reportAsOf`/`sourceObservedAt`** | Presents stale metrics as live reality. | Include snapshots and freshness metadata. |
| **Merging UNKNOWN into DENIED/VERIFIED** | Masks unobserved exposure. | Dedicated state for unverifiable paths. |
| **Hiding orphan/unmapped accounts** | Ownerless accounts vanish from reports. | Report unknown populations and exceptions. |
| **Counting only human accounts** | Service principals hold broad unchecked access. | Run non-human campaigns and roll-ups. |
| **Ignoring nested groups/direct grants** | Misses effective privileges. | Grant-path inventory and app readback. |
| **Treating risk exceptions as remediated** | Makes risk permanent invisibly. | Exceptions require expiry, owner, remediation. |
| **Measuring Leavers from decision time** | Hides exposure between termination and decision. | Measure from authoritative `effectiveAt`. |
| **Unnormalized cross-period scope** | Trend comparisons lose meaning. | Disclose denominators and scope shifts. |
| **Filtering only role names containing `admin`** | Misses escalation paths. | Analyze permissions, delegations, tokens. |
| **Unrestricted entitlement/secret exports** | Leaks privilege maps/credentials. | Least-privilege reporting, masking, audits. |
| **Purging history post-remediation** | Cannot measure exposure windows or SLAs. | Immutable event logs and versioned snapshots. |

## 31. Access Review Report Authoring and QA Checklist

### 31.1. Scope, Data, and Keys

1. Are **period, timezone, `reportAsOf`, `snapshotAt`, and `sourceObservedAt`** specified?
2. Are **in-scope population**, campaign population, and justified exclusions clear?
3. Is the review-item unit (**principal–entitlement–resource scope** or other) documented in the report?
4. Are Person/Engagement, `accountId`, `workloadId`, issuer/tenant, and target roles separated?
5. Does inventory cover **IdP/directory, SCIM, app-local grants, cloud IAM, PAM, API keys, and sessions** per scope?
6. Does the role catalog carry **owners, risk tiers, permissions, scopes, and versions**?
7. Are ownerless, unmapped, or unreadable targets logged as **gaps** rather than silently dropped?

### 31.2. Review and Decisions

8. Did reviewers hold **authority at decision time**, independence per policy, and zero self-approval?
9. Are **RETAIN, REVOKE, REDUCE, REPLACE, INVESTIGATE, and exceptions** separated?
10. Were decisions checked against stale role definitions or post-Mover managers?
11. Do high-risk/privileged items hold scope, reason, `expiresAt`, and required evidence?
12. Are **coverage**, **in-campaign decision completion**, and **full-population decision coverage** reported separately?
13. Are pending and overdue measured against `dueAt` rather than campaign close?
14. For multi-reviewer items, is double-counting prevented?

### 31.3. Remediation and Effective Access

15. Are **decision**, **execution command**, **provider ACK**, and **access verified** separated?
16. Does every REVOKE/REDUCE obligation carry an owner, target, SLA, and `remediationTaskId`?
17. Are target roles/groups/entitlements and grant paths read back?
18. For Leavers/Movers, are **sessions/tokens, PATs/API keys, and app-local roles** inspected per risk scope?
19. Are stale retries blocked from re-granting post-Leaver via `sourceVersion`/`effectiveAt`?
20. Do FAILED/UNKNOWN remediations stay tracked in exception registers and dashboards?
21. Does confirmed residual access state severity, evidence, exposure window, and mitigation plans?
22. Is **verified remediation rate** distinguished from % decisions completed and % HTTP success?

### 31.4. Audit, Quality, and Security

23. Is end-to-end lineage **HRIS/IGA event → review item → decision → provider → verification** intact?
24. Are item uniqueness, total consistency, and source freshness validated?
25. Are **unobservable** systems/rights and cross-period scope shifts explained?
26. Are privileged/SoD, orphaned workload, role expiry, and review/revoke latency KPIs reported appropriately?
27. Do executive dashboards highlight **top risks, owners, `dueAt`, and actions** rather than vanity metrics?
28. Are report viewing/exports restricted, excess PII masked, and tokens/passwords/private keys excluded?
29. Are CSV/XLSX exports protected against **formula injection** and privilege metadata leaks?
30. Have owners signed off on **scope, formulas, source data, and conclusion limits** before release?

## 32. Conclusion: Good Reports Help Eliminate Excess Access

A trustworthy **access review report** does not stop at completion pie charts, nor treat clicking “Revoke” as proof access disappeared. It connects four layers:

~~~text
COMPLETE SCOPE
    ↓
AUTHORIZED DECISIONS
    ↓
EXECUTED ENTITLEMENT CHANGES
    ↓
VERIFIED EFFECTIVE ACCESS
    ↓
OPEN EXCEPTIONS TRACKED TO CLOSURE
~~~

**Remember:** **Access review reports must cleanly separate population coverage, reviewer decision completion, remediation progress, and verified effective access.** Metrics require **explicit denominators, timestamps, scopes, sources, and reproducible evidence**; out-of-campaign accounts, privileged rights, SoD conflicts, residual sessions/tokens, and UNKNOWN states must be reported candidly. Integrating reporting with **Joiner–Mover–Leaver, HRIS, IdP/SSO, SCIM, RBAC/ABAC, PAM, workload identities, and auditing** lets enterprises prove not only that access was *reviewed*, but **which privileges need reduction, who is accountable, whether revocation succeeded, and what risks remain to resolve**.
