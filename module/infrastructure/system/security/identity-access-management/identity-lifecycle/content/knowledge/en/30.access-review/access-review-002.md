# User-Centric Access Review: Reviewing All Access Rights of an Identity

**User-centric access review** (also called *user-based access certification*) is an access review approach organized around **each individual user identity**: aggregating all accounts, roles, groups, entitlements, privileges, and exceptions held across systems; identifying why each right exists; and having authorized reviewers evaluate which rights **remain necessary, properly scoped, and must be retained, modified, or revoked**.

Unlike inspecting a single group or application, the user-centric perspective asks: **“What can this person currently do across all relevant systems, and is all of that access still aligned with their current job?”** For example, an employee transferring from Sales to Audit might be granted `audit-reader` while still retaining `crm-editor`, data export permissions, a PAM privileged session, and a local account on a legacy application. User-centric reviews surface **privilege creep** and **residual access** that looking only at newly assigned roles would miss.

This lesson belongs to the **Access review** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`, covering **Joiner–Mover–Leaver (JML)** identity lifecycle management—from identity proofing and account creation to access provisioning, review, and revocation upon role changes or offboarding. It connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and actual-access reconciliation**. User-centric review is a **detective and attestation control**, not a replacement for preventive controls at access enforcement points.

After this lesson, you will be able to design a user-centric review campaign; define the in-scope users and entitlements; distinguish assigned, inherited, and effective access; select reviewers; process keep, revoke, modify, or exception/escalation decisions; track remediation through verification; and apply reviews across employees, contractors, Leavers, privileged accounts, and workloads.

## 1. What Is Access Review, and Why Review by User?

**Access review** is the process by which an authorized person or role **re-confirms the validity and continued need for access rights**. A permission approved when initially granted is not guaranteed to remain appropriate when a user switches teams, changes projects, is promoted, or leaves.

Reviews can be organized along different axes:

| Review Type | Primary Axis | Core Question |
| --- | --- | --- |
| **User-centric** | One identity and all related rights | What rights does An currently hold? Which are still needed for An’s job? |
| **Role/group-centric** | One role or group | Who holds `finance-approver`? Are those members still eligible? |
| **Application-centric** | One application | Who has access to CRM and at what level? |
| **Sensitive entitlement** | One risky permission or capability | Who can export data or administer production? |
| **Resource/data-centric** | A dataset, repository, or tenant | Who can view financial data for `org-17`? |
| **JML event-triggered** | Joiner, Mover, Leaver, and exceptions | Did a recent HR event invalidate legacy access? |

User-centric reviews are particularly valuable when assessing the **overall access posture** of an individual—especially across multiple applications, out-of-band direct grants, nested groups, and temporary privileges.

However, a user-centric review is **not automatically complete** if connectors cover only a few applications. A campaign must explicitly declare **which systems were inspected, data freshness, and unobserved gaps** so it does not create the false impression that “all user access is certified” while uncollected sources remain.

## 2. What Is the Reviewer Certifying?

A sound review decision goes beyond asking “do you agree this person may keep access?” The reviewer is attesting to:

1. **Correct identity:** Entitlements belong to the right person and HR relationship, without mis-linking accounts due to matching emails or usernames.
2. **Valid justification:** Access supports an active role, duty, contract, or project.
3. **Least privilege:** Permissions, actions, and resource scopes do not exceed operational need.
4. **No conflicts:** No Separation of Duties (**SoD**) violations, such as both creating and approving the same transaction.
5. **Clear provenance:** Granted via business role, group, direct entitlement, exception, or PAM/JIT, with an identifiable grant owner.
6. **Valid timeframe:** Temporary rights remain within approved bounds; privileged rights do not persist indefinitely without cause.
7. **Verified execution:** After a revoke/modify decision, target state and effective access have been verified.

**A KEEP decision does not certify “this person is trustworthy forever.”** It attests to access within **the review’s scope and point in time**, provided evidence is sufficient. If roles, duties, or policies change afterward, access must be re-evaluated under JML and active controls.

### Cross-System Example

Suppose An, `identityId=iam-user-1042`, works in internal audit. A user-centric review might surface:

| Entitlement | Source | Initial Status | Issue to Evaluate |
| --- | --- | --- | --- |
| `portal-user` | Employee baseline group | Active | Still ACTIVE and needs portal? |
| `audit-reader` | IAM business role | Active | Correct report scope? |
| `crm-editor` | Old Sales group | Active | Residual access after Mover? |
| `finance-export` | Direct SaaS assignment | Active | Who approved? Need full export? |
| `prod-operator` | PAM/JIT exception | Valid on system | Has the ticket already closed? |
| `local-admin` | Local account on legacy system | Unverified | Needs separate discovery/reconciliation |
| Issued sessions/tokens | IdP/application | May still be valid | Does revoking the role cut access immediately? |

The campaign might retain `portal-user` and `audit-reader`, revoke `crm-editor`, modify the scope of `finance-export`, review `prod-operator`, and flag `local-admin` as **insufficient data**. Never choose “Approve All” simply because An is still employed.

## 3. Scope and Unit of Review: Identity, Account, Entitlement, and Grant

Before reviewing, model **the relationship between people and accounts**.

| Object | Meaning | Example |
| --- | --- | --- |
| **Identity** | Stable business identity managed by IAM | `iam-user-1042` |
| **Person/worker record** | Authoritative HR/contractor record | `EMP-0102` |
| **Target account** | Technical account in an app/IdP | `user-735` in CRM |
| **Role** | Functional grouping of permissions | `audit-reader` |
| **Group membership** | IdP/directory group relationship | `cn=finance-readers` |
| **Entitlement** | Specific right in a target system | `report.export`, `tenant.admin` |
| **Grant / assignment** | Record of an entitlement granted to an identity | `grant-884`, source, approval, expiry |
| **Effective access** | Actions actually permitted at PEP/API | `document.read` on a specific tenant |

**One person can own multiple target accounts**, including a separate privileged account distinct from daily work accounts. Conversely, a service account may have had multiple custodians over time. User-centric reviews must avoid:

- Missing secondary accounts, local accounts, privileged accounts, or pre-SSO accounts.
- Merging two different people’s accounts due to shared names or emails.
- Treating target usernames as immutable keys when usernames can change.
- Counting one permission twice as two independent justifications just because it surfaces via multiple groups.
- Missing direct grants because collection reads only IdP roles.

### Identity Mapping Is a Prerequisite

Use **stable IDs** and verified mappings across HRIS, IAM, IdP, directories, and applications. Email, username, DN, or display name can change during Mover, rename, or rehire events. When mapping is **uncertain**, route to **exception review** rather than merging two accounts automatically.

## 4. Access Inventory: Collecting Data Before the Campaign

User-centric review is only as good as the **breadth and freshness** of the access inventory. Typical sources include:

- **HRIS or contractor management:** Relationship, org unit, manager, effective dates, status.
- **IAM/IGA:** Identity IDs, business roles, entitlement catalog, approvals, exceptions, and grant sources.
- **IdP/directory:** Accounts, groups and memberships, lock state, login policies.
- **SCIM/API connectors:** Accounts, groups, application roles, licenses, or grants per target capability.
- **PAM/PIM:** Privileged accounts, eligible/active roles, JIT grants, and sessions.
- **Cloud/DB/Kubernetes:** IAM roles, database privileges, RBAC namespaces, direct grants.
- **Business applications:** Owners, tenants, object-level shares, or permissions.
- **Audit/usage:** Access usage signals, though never as sole justification to retain access.

| Data Attribute | Why Needed for Review | Risk if Missing |
| --- | --- | --- |
| `collectedAt` | When was the snapshot captured? | Reviewing stale pre-Mover data |
| `sourceSystem` | Where did the data originate? | Confusing expected IAM access with target reality |
| `completeness` | Were all pages, OUs, tenants, and scopes read? | Missing accounts or entitlements |
| `identityMappingConfidence` | Is the account linked to the right person? | Revoking the wrong person’s account |
| `grantSource` | Why does the access exist? | Not knowing which role justifies the right |
| `resourceScope` | Which objects does the permission cover? | Assuming single-project read when it is tenant-wide |
| `validUntil` | When does the grant expire? | Temporary exceptions becoming standing rights |
| `riskClass` | Entitlement sensitivity | Admin roles reviewed like basic access |

**A successful API response does not prove inventory completeness.** Verify pagination, connector permissions, query limits, replication lag, and targets lacking full read support. If data reliability is questionable, mark it **UNKNOWN/INCOMPLETE** and follow up rather than letting reviewers certify an apparently complete table.

## 5. Assigned Access Differs from Effective Access

A user may be **listed in a role** yet permitted only a subset of actions under ABAC; conversely, they may lack an official IAM role yet hold access via direct grants or nested groups.

Distinguish:

| Layer | Meaning | Example |
| --- | --- | --- |
| **Direct assignment** | Right assigned directly to an account | Application role `crm-editor` |
| **Group-based** | Right via group membership | `finance-readers` |
| **Inherited/transitive** | Right via hierarchical groups/roles | Higher role inherits read access |
| **Eligible privileged access** | Can activate privilege when conditions are met | PAM role eligible but inactive |
| **Active privileged access** | Privilege active for a bounded window | Open JIT session |
| **Resource-level share** | Access via shared record/folder/dataset | Directly shared document |
| **Effective authorization** | Final outcome after PEP/PDP, denies, ABAC, and state | Whether invoice 782 can actually be edited |

User-centric reviews should display **grant provenance** and, where feasible, **the effective access path**.

Example:

```text
iam-user-1042
  └─ memberOf: finance-operations
      └─ nestedGroup: global-reporting
          └─ applicationRole: report-exporter
              └─ permission: reports.export
```

If reviewers see only `finance-operations` without knowing the nested group grants `reports.export`, they cannot gauge true risk. Conversely, listing too many duplicate paths causes **review fatigue**. Interfaces should group by application, duty, and risk level while preserving **provenance and expandable detail**.

### Roles Inside Tokens May Be Stale

An IdP might issue an access token containing a role at 08:30; a Mover event removes the role at 09:00; the API trusts the token until 10:00. An IdP inventory at 09:15 shows the role gone, yet **effective access** persists at the API. For sensitive remediations, account for sessions, tokens, caches, revocation/introspection support, and runtime checks at the PEP.

## 6. Reviewer Roles: Who Has Authority to Certify?

User-centric campaigns commonly route all employee entitlements to **direct managers**, yet managers **do not necessarily understand technical permission semantics**. Different rights may require different reviewers or layered checks.

| Reviewer | Suitable Knowledge | Common Limitations |
| --- | --- | --- |
| **Line manager** | Current job duties, HR relationship, projects | May not understand `db_owner` or `iam:PassRole` |
| **Application owner** | App role model and functions | May not know if an individual still needs a specific task |
| **Data owner** | Data sensitivity, data and tenant access | Does not directly manage HR personnel |
| **Role owner** | Business roles, permission mappings, SoD | May not see out-of-catalog direct grants |
| **Security/IAM governance** | Risk, privileges, separation of duties, policy | Cannot unilaterally decide every person’s business need |
| **Workload owner** | Machine account purpose, dependencies, API scopes | Must coordinate with target administrators |

**Never force an unequipped reviewer to sign off on everything** just to hit completion metrics. Design a **two-step review**: managers confirm job need, app/data owners confirm specific entitlements, and Security checks high-risk rights.

### Separation of Review Duties

Reviewers should not **self-certify their own sensitive access** where policy requires independence. Also prevent reviewers from editing policies or source data and then certifying the outcome. Viewing evidence, making decisions, and executing remediation should be separated as risk dictates.

### Delegation

When a manager is on leave, allow **time-bound, approved review delegation**. Log delegator, delegate, scope, expiration, and justification; never auto-reassign to an arbitrary person without verifying authority.

## 7. Decisions Reviewers Can Make

Never rely on a single **Approve All** button. For each entitlement or logical entitlement group, reviewers can choose:

| Decision | Meaning | Workflow Consequence |
| --- | --- | --- |
| **KEEP / CERTIFY** | Retain access within confirmed scope | Record reason, evidence, and next review date |
| **REVOKE** | Access is no longer justified | Create remediation to remove target entitlement and verify |
| **MODIFY / REDUCE** | Function still needed, but scope is too broad | Provision narrow valid scope, then remove broad access; verify to prevent disruption |
| **ESCALATE** | Needs evaluation by another owner/specialist | Route to proper owner with SLA |
| **NEEDS_INFO** | Missing justification or low-confidence mapping | Request additional evidence; do not auto-certify |
| **EXCEPTION** | Temporary retention needed for urgent/special reason | Risk-based approval with clear scope and expiry |
| **NOT_APPLICABLE / WRONG_IDENTITY** | Access linked to wrong person or out of campaign scope | Investigate identity mapping; do not edit blindly |

**Decision labels vary by engine.** What matters is that **review outcomes translate into trackable actions**, rather than closing immediately when a reviewer clicks Revoke.

### KEEP Requires Justification

“Still employed” is too vague for privileged access. For `prod-admin`, reviewers should identify the task, frequency, application, scope, and why read-only or JIT cannot be used instead.

### MODIFY Is More Complex Than REVOKE

If someone needs reports only for `org-17` but holds `report-all-tenants`, reducing access may require:

1. Confirming a narrower alternative entitlement exists.
2. Approving and provisioning the narrower right.
3. Verifying the new access works for legitimate tasks.
4. Revoking the old broad right.
5. Reconciling state and recording rationale.

Check SoD and change ordering: for high-risk conflicts, it may be necessary to **revoke broad access first** to prevent retaining out-of-scope privilege.

## 8. State Machine of a User-Centric Review Campaign

A campaign is not finished merely because all reviewers clicked a button. Separate **decision collection** from **remediation execution**.

```mermaid
flowchart TD
    A[DEFINE_SCOPE - Select users and systems] --> B[COLLECT - Gather inventory]
    B --> C[VALIDATE - Check mappings and data]
    C --> D[ASSIGN_REVIEWERS]
    D --> E[IN_REVIEW]
    E --> F{Reviewer decision?}
    F -- KEEP --> G[RECORDED_CERTIFICATION]
    F -- REVOKE --> H[REMEDIATION_QUEUED]
    F -- MODIFY --> H
    F -- NEEDS_INFO --> I[AWAITING_INFO]
    I --> E
    F -- ESCALATE --> J[ESCALATED]
    J --> E
    H --> K[EXECUTING]
    K --> L[VERIFYING_TARGET]
    L --> M{Desired state achieved?}
    M -- Yes --> N[REMEDIATED]
    M -- No --> O[PARTIAL_OR_FAILED]
    O --> P[Owner-assigned retry/manual remediation]
    P --> K
    G --> Q[CHECK_CAMPAIGN_COMPLETENESS]
    N --> Q
    Q --> R[CLOSED_WITH_EVIDENCE]
```

This diagram shows a **reference workflow**. Some systems add `OVERDUE`, `CANCELLED`, `SUSPENDED`, or `EXCEPTION_APPROVED`. Across many users and entitlements, overall campaign closure must rely on mandatory items having both decisions **and satisfactory remediation**.

### States That Must Not Be Equated

| State | What Can Be Claimed? | What Cannot Be Claimed? |
| --- | --- | --- |
| `ASSIGNED` | Assigned to reviewer | Access has been evaluated |
| `IN_REVIEW` | Under examination | Decision has been reached |
| `DECIDED_REVOKE` | Reviewer requested removal | Access has disappeared at target |
| `REMEDIATION_QUEUED` | Work item created | Connector has executed |
| `REMEDIATION_APPLIED` | API/connector applied per target semantics | Effective access is blocked on all sessions |
| `VERIFIED_REVOKED` | Expected state verified at target | Other access outside review scope was also removed |
| `EXCEPTION_GRANTED` | Retained under conditional exception | Access is retained indefinitely |
| `CLOSED` | Campaign closure criteria met | Future reviews are no longer needed |

**100% reviewer completion does not mean 100% revocation success.** This is one of the biggest misconceptions when measuring access review effectiveness.

## 9. Step-by-Step Implementation of a User-Centric Campaign

### Step 1 — Define Objectives and Scope

Before launching a campaign, determine:

- Which **employees**, **contractors**, **partners**, and **privileged accounts** are included?
- Which applications/tenants/OUs are in scope?
- Which entitlements are **mandatory to review**, and can low-risk baseline roles follow policy-permitted exclusions?
- Which rights require higher-frequency review: admin, export, sensitive data, SoD rights, unusually long JIT grants?
- Who are the owners, reviewers, backup reviewers, and exception approvers?
- How fresh must snapshot data be?
- What criteria define campaign closure?
- Who handles missing data or overdue reviewers?

**Never claim “all user access was reviewed” if only the IdP and two SaaS apps were in scope.** Declare coverage so periods can be compared fairly.

### Step 2 — Confirm Identities and JML Status

Retrieve verified HR/contractor status:

- Stable `identityId`, relationship type, unit/project, and current manager.
- `effectiveAt` for Mover/Leaver.
- Contract start/end dates.
- Other valid concurrent relationships (e.g., someone who is both an employee and holds a partner role).
- Rehire rules and linking of old/new accounts.

If a Leaver still has an ACTIVE account, that is a **high-priority finding**. Do not wait for a manager to click Keep/Revoke to block clearly unjustified access; execute authorized offboarding and record it in the review.

### Step 3 — Collect and Normalize Entitlements

Build each identity’s account and entitlement list with:

- Application, environment, tenant, and target account ID.
- Specific role/group/permission, direct vs. inherited.
- Resource-level scope, if applicable.
- Grant source: business role, access request, JIT, manual, nested group.
- Owner, approval, `validUntil`, last modified time.
- Risk classification and usage data (if available).
- Snapshot timestamp, read completeness, and mapping confidence.

**Normalization must not erase semantics.** `read` in one tenant is not `read` organization-wide. `admin` in app A is not equivalent to `admin` in app B. UIs may group items, yet must let reviewers inspect necessary details.

### Step 4 — Assign Reviewers and Decision Policies

Assign managers for job justification; app/data owners for specialized entitlements; Security/IAM for SoD or privileged rights. Out-of-catalog direct grants require a path to find an accountable owner rather than being auto-treated as valid.

### Step 5 — Make Evidence-Based Decisions

Reviewers select **KEEP, REVOKE, MODIFY, ESCALATE, or NEEDS_INFO** for in-scope rights, recording reason, version, and timestamp. Disable “Approve All” shortcuts for special rights lacking evidence when policy demands item-level attestation.

### Step 6 — Generate Remediation and Control Execution

Convert REVOKE/MODIFY decisions into target-specific tasks with owners, SLAs, and grant correlation. Avoid uncontrolled removals when another valid role shares the same underlying entitlement.

### Step 7 — Read Back and Verify Effective Access Where Needed

After connector success, read back account/role/group state at the target. For privileged access or sensitive resources, consider sessions, tokens, API policies, and local access paths. If verification is unsupported, record **UNKNOWN or MANUAL_VERIFICATION_REQUIRED** rather than reporting false success.

### Step 8 — Close the Campaign and Schedule the Next Cycle

A campaign closes when all mandatory items are reviewed, remediations are verified or moved to **policy-approved exceptions**, and remaining findings have owners/SLAs. Produce reports on coverage, decisions, remediation, overdue items, and open risks.

## 10. Example User-Centric Review Record

The following is an **illustrative schema**, not a standard IGA/SCIM API.

```yaml
campaignId: review-q4-2026
reviewId: review-user-1042
subject:
  identityId: iam-user-1042
  workerType: employee
  employmentStatus: ACTIVE
  department: audit
reviewer:
  identityId: iam-manager-17
  role: line-manager
snapshotAt: "2026-11-20T02:00:00Z"
identityMappingStatus: VERIFIED
coverage:
  - corporate-idp
  - crm-saas
  - reporting-app
items:
  - itemId: rev-101
    target: reporting-app
    targetAccountId: report-735
    entitlement: audit-reader
    grantSource: IAM_ROLE
    risk: medium
    decision: KEEP
    reason: Needed for current audit responsibilities
  - itemId: rev-102
    target: crm-saas
    targetAccountId: crm-294
    entitlement: crm-editor
    grantSource: STALE_GROUP
    risk: high
    decision: REVOKE
    reason: Former Sales role after Mover
    remediationStatus: QUEUED
  - itemId: rev-103
    target: corporate-idp
    entitlement: prod-operator
    grantSource: PAM_JIT
    risk: critical
    decision: ESCALATE
    escalationOwner: platform-security
status: REMEDIATION_PENDING
```

Note two points:

- `snapshotAt` shows the **observation time**, not that data remained current at campaign close. Post-snapshot Mover/Leaver events must be accounted for.
- `decision=REVOKE` with `remediationStatus=QUEUED` **does not mean access is revoked**. Target outcomes must still be tracked.

### Audit Event for a Decision

```json
{
  "eventId": "review-decision-0192",
  "campaignId": "review-q4-2026",
  "reviewId": "review-user-1042",
  "itemId": "rev-102",
  "actorId": "iam-manager-17",
  "decision": "REVOKE",
  "reasonCode": "ROLE_NOT_REQUIRED_AFTER_MOVER",
  "policyVersion": "review-policy-v8",
  "decidedAt": "2026-11-21T07:12:00Z",
  "correlationId": "review-flow-82a1"
}
```

Audit records must link to **target operations and verification outcomes**, not stop at the reviewer’s decision.

## 11. Post-Review Revocation Principle: Remove the Invalid Basis, Do Not Delete Blindly

One entitlement may originate from **multiple sources simultaneously**. For example:

```text
iam-user-1042
  ├── businessRole: audit-reader -------> reports.read
  └── approvedProjectGrant: PRJ-882 ---> reports.read
```

If the reviewer revokes `audit-reader`, `reports.read` may remain valid via project grant `PRJ-882`. A workflow that removes memberships without checking provenance might:

- **Wrongly revoke** access still required for an approved duty.
- **Fail to fully revoke** access because another grant keeps re-issuing the entitlement.
- Be re-provisioned automatically by a connector or policy immediately after manual deletion.

Appropriate approach:

1. Link each review item to its **specific grant source/assignment**.
2. Recompute **desired entitlements** across all valid bases.
3. Determine target actions considering SoD and risk.
4. Revoke or narrow **unjustified access**.
5. Ensure no other provisioning flow automatically re-grants the access.
6. Read back observed state and, for critical rights, verify effective access.

**REVOKING one grant does not necessarily remove the final permission if another basis exists.** If the reviewer requires the user **to lose that action entirely**, identify and address all grant paths and relevant policies—not just one assignment.

## 12. User-Centric Review in Joiner

During **Joiner**, initial access checks can serve as a **baseline review**: new hires receive access matching their duties and start date without out-of-policy privileges.

| Aspect | Check | Expected Outcome |
| --- | --- | --- |
| HR identity | Verified source record and ID | No mis-linked person |
| Effective date | Has valid start time arrived? | Business access not opened prematurely |
| Baseline role | Only catalog-permitted roles | No “just in case” admin grants |
| Group/IdP | Correct groups for duties | No excess nested memberships |
| SCIM app role | Application entitlements synced accurately | No duplicate accounts created |
| Privileged account | Separate basis and higher approval | No default production rights |
| Effective access | API enforces tenant/scope | Baseline role does not expose all data |

**Do not turn Joiner review into manual re-approval of well-controlled baseline rights** if policy permits auto-certification. However, check high-risk exceptions and potential role/attribute mapping errors.

### Example: Joiner with Privileged Access

An joins the engineering team. An admin grants `prod-admin` to “avoid slowing work down.” User-centric review flags that this role is outside the Joiner baseline, lacks approval, and does not fit An’s duties. The proper decision is **REVOKE/ESCALATE** based on risk, while fixing the provisioning workflow that caused over-granting.

## 13. User-Centric Review in Mover

**Mover** scenarios strongly require review because employees easily accumulate access. When someone changes departments or projects, IAM should **recompute desired state**, remove old rights, and grant new approved rights.

Example: An transfers from Sales to Audit:

| Entitlement | Pre-Mover | Expected Post-Mover | Decision |
| --- | --- | --- | --- |
| `employee-basic` | Yes | Yes | KEEP |
| `crm-editor` | Yes | No | REVOKE |
| `audit-reader` | No | Yes if approved | Granted via separate workflow |
| `finance-export-all` | Possibly manual grant | Keep only if specific duty exists | MODIFY/REVOKE |
| `sales-dashboard-local` | Yes | No | REVOKE |
| Sales PAM privileged role | Possibly eligible/active | No longer justified | REVOKE and check sessions |

User-centric review catches **out-of-band IAM access** missed by Mover workflows: local accounts, direct SaaS roles, nested groups, legacy projects, or active access keys.

### Do Not Wait for Periodic Campaigns to Handle Movers

Once HR confirms a Mover is effective, obsolete access should be adjusted **event-driven**, not left until next quarter’s campaign. Periodic user-centric review serves as an **independent check** to catch unrevoked rights and uncover connector or role-mapping bugs.

### SoD During Role Transitions

Someone who previously created payment orders now moves into payment approval. Retaining the old right may violate **Static Separation of Duties**. Even after removing the old role, the application must still block the user from **approving transactions they created** via business-data SoD checks.

Reviewers must catch both **role conflicts** and **object-level conflicts**, not just look at entitlement names.

## 14. User-Centric Review in Leaver

When a user becomes a **Leaver**, access tied to the ended relationship must be revoked via **authorized offboarding**, never waiting solely for reviewer confirmation.

Priority checks:

1. **IdP/directory:** Is the account disabled and new sign-in blocked?
2. **SCIM/SaaS:** Are accounts and application roles removed/deactivated per policy?
3. **Local accounts:** Are non-SSO accounts still active?
4. **Direct roles/groups:** Do manual grants or nested groups persist?
5. **PAM/JIT:** Do privileged sessions, keys, eligible roles, or temporary grants remain?
6. **Sessions/tokens:** Are access tokens, refresh tokens, and local sessions still usable?
7. **Shared resources:** Is direct access to folders, databases, projects, or objects addressed?
8. **Workload ownership:** Are scripts, CI/CD, and machine accounts owned by this person handed over?
9. **Audit and work data:** Preserved per policy without allowing continued Leaver access?

**Account deletion in one directory is not proof all access is gone.** Sessions, self-contained tokens, local SaaS accounts, or standalone keys may remain.

### Leaver Review as Post-Revocation Attestation

Rather than asking “Keep or remove?” for access whose basis has ended, review can run as **post-offboarding attestation**: verify access is blocked and revoked, catch residual findings, and assign remediation owners and SLAs.

### Rehire

Returning personnel must have their identity and current relationship verified. Do not automatically restore prior entitlements simply because email or username matches. Reviews must assess current roles, stale exceptions, reusable accounts, and expired approvals.

## 15. Contractors, Partners, and Multiple Relationships

Not every user is a full-time employee. Contractors or partners may have **contract end dates**, **internal sponsors**, separate tenants, or project-scoped access.

| Scenario | Review Question |
| --- | --- |
| Contractor contract ends | Did the sponsor confirm a valid extension? If not, is access revoked? |
| Partner switches projects | Were all old-project grants removed? |
| Person has two valid engagements | Which rights belong to each engagement, and should they stay independent? |
| Contractor holds admin role | Why is privilege needed and when does it expire? |
| Sponsor leaves the organization | Who assumed approval/review responsibility for the contractor? |
| User lacks clear HR record | Is there another authoritative source, or is this an orphan identity? |

**A missing HR record does not automatically mean Leaver in every organization**, as some partners are managed in external systems. However, lacking an identifiable **authoritative source or owner** for the relationship is an investigative finding—never certify access by guesswork.

## 16. Privileged Accounts and PAM in User-Centric Review

An engineer may hold:

- Regular account: `an.nguyen`.
- Admin account: `adm-an.nguyen`.
- Cloud role `prod-operator`.
- PAM/PIM eligibility to activate a role.
- Active JIT grant for a few hours.
- Dedicated SSH credentials or API keys.

Aggregating only the regular account’s IdP roles **misses real privileges**.

### Eligible vs. Active

An **eligible** role lets the subject activate privilege upon meeting conditions; it remains a **privileged access capability** requiring review even if inactive at snapshot time. Active/JIT roles also require checking **open sessions, grant duration, and actions taken**.

### Privileged Access Requires Stronger Evidence

Reviewers should inspect:

- Specific task or function requiring privilege.
- Target owner, environment/tenant scope, and blast radius.
- Why read-only roles or short-lived JIT cannot be used.
- Approvals and SoD.
- Activation frequency, timing, and privileged session/command audits.
- Non-PAM access paths and separate credentials.

**Not every admin role must be immediately revoked**, yet unjustified or ownerless privileges must never default to KEEP.

## 17. Service Accounts and Workloads Cannot Be Reviewed Like Employees

**Service accounts, service principals, CI/CD runners, workload identities, and OAuth clients** are not direct employees. They require a certification model grounded in **technical ownership and purpose**.

| Field | Question to Answer |
| --- | --- |
| Workload principal ID | Which machine identity is this? |
| Owner/team | Who is accountable and approves access? |
| Business/technical purpose | Which job or service uses it? |
| Environment | Development, staging, or production? |
| API scope/resource | What operations on which resources are allowed? |
| Credential type | Workload federation, certificate, secret, or API key? |
| Rotation/expiry | Are secrets managed and expiring properly? |
| Last observed use | Is there evidence of activity? Impact if removed? |
| Dependencies | Which services will break if access is lost? |
| Decommission plan | How is access revoked when the workload retires? |

For example, `report-sync-prod` holds `tenant.admin` when it needs only `reports.write` on `org-17`. Review can decide **MODIFY** toward least privilege, update API scopes, test the job, and revoke the overbroad role.

**Do not use an employee’s departure to automatically delete every service account they managed** if the service remains essential. Transfer ownership, evaluate/rotate credentials the former owner may have known, and review workload access separately.

### Application-Only vs. User-Delegated Access

OAuth Client Credentials represent the **workload’s** rights, not proof a user is authorized for a business operation. When a backend uses an app-only token, evaluate the **caller’s permissions** for user-triggered actions to avoid *confused deputy* vulnerabilities.

## 18. Detecting Orphaned and Dormant Access

Two common finding categories:

- **Orphaned access:** Access or accounts with no remaining owner, valid identity mapping, or accepted relationship.
- **Dormant access:** Accounts/rights showing no observed usage over a period within observability bounds.

**Do not equate “no usage logs” with “definitely unneeded access.”** Rights may support disaster recovery, periodic audits, quarter-end work, or systems lacking telemetry. Still, long-unused sensitive rights are a useful signal to ask owners to explain, narrow, or move to JIT.

| Finding | How to Check | Remediation Direction |
| --- | --- | --- |
| No owner found | Check HR/contractor/workload registries | Escalate, assign owner, contain risk per policy |
| Account unlinked to identity | Check target ID, source, and mapping | Do not auto-merge; handle as exception |
| Privileged account long unused | Evaluate jobs, emergency use, and telemetry | Consider disabling or JIT after dependency checks |
| Expired grant | Reconcile `validUntil` against target state | Revoke and verify |
| Unused yet broad entitlement | Ask owner about true duties | Reduce scope, revoke, or time-bound exception |
| Service principal with no deployment | Check CI/CD, scheduled jobs, API usage | Safely decommission and revoke credentials |

**Never let reviewers select KEEP on access with an unknown subject or unclear function just to close a campaign.** High-risk cases require policy-driven escalation.

## 19. Risk-Based Review: Frequency and Depth Need Not Be Equal

Some entitlements are low-risk baseline access; others cover production admin, sensitive data export, or payment approval. Reviews should tune **cadence, approvers, and evidence requirements** by risk.

Example tiering **defined by the organization**, not mandatory fixed intervals:

| Risk Tier | Access Type | Suggested Review Approach |
| --- | --- | --- |
| **Low** | Routine portal/read-only | Manager review on broad cadence, aided by automation |
| **Medium** | Group-based business edits | Manager + app owner within scope |
| **High** | Data export, financial approval, multi-tenant roles | More frequent; inspect SoD and usage |
| **Critical** | Production admin, grant management, IAM policy editing, vault admin | Resource owner + Security; prefer JIT and session monitoring |
| **Unknown provenance** | Ownerless direct grants, unresolved mappings | Exception handling; no auto-certification |

Do not treat a fixed interval like “30 days” as universal for all products; cadence depends on risk, regulations, staff turnover, and operational capacity.

### Periodic vs. Event-Driven Review

- **Periodic campaign:** Catches accumulated drift and re-certifies access on schedule.
- **Event-driven review:** Triggered on Mover, manager change, project shift, privilege elevation, anomalies, or Leaver.
- **Continuous control:** Automatically detects out-of-catalog grants, expired access, orphans, or SoD conflicts.

These mechanisms **complement one another**. Never wait for next quarter’s review to revoke access invalidated by a JML event today.

## 20. SoD and Effective Permissions in User-Centric Review

**Separation of Duties (SoD)** requires that no single subject hold conflicting duties simultaneously. User-centric review makes cross-application combinations visible.

Example:

| Entitlement | Application | Risk When Combined |
| --- | --- | --- |
| `invoice.create` | ERP | Creates invoices |
| `invoice.approve` | ERP/Approval service | Self-approves own invoices |
| `vendor.create` | Vendor management | Creates vendors |
| `payment.execute` | Banking gateway | Creates vendor and pays it |
| `audit.log.modify` | Audit platform | Alters trails after sensitive actions |

SoD must evaluate **effective access**, not just role names. An entitlement may arise via nested groups, application roles, or direct permissions.

Distinguish:

- **Static SoD (SSD):** Prohibits holding conflicting roles/rights simultaneously.
- **Dynamic SoD (DSD):** Restricts activating conflicting roles in the same session/context.
- **Transaction/object-level SoD:** Prevents someone from approving a specific record they created, even in a different session.

**Review does not replace the PEP/API.** Even if a reviewer selects REVOKE, the API must still enforce per-transaction SoD at request time.

## 21. How Review Decisions Lead to Remediation

Every decision must convert into an **attributable, owned, and verified** action.

```mermaid
sequenceDiagram
    participant R as Reviewer
    participant IGA as IAM / IGA Workflow
    participant HR as HRIS / Trusted lifecycle
    participant C as Connector / SCIM API
    participant T as Target system
    participant V as Verification / Audit
    R->>IGA: REVOKE An's crm-editor entitlement
    IGA->>HR: Check status and identity mapping
    HR-->>IGA: Identity ID and latest status
    IGA->>IGA: Recompute desired grant + approvals + SoD
    IGA->>C: Remove unjustified grant
    C->>T: Execute target-specific change
    T-->>C: Acknowledge / async result
    C-->>IGA: Applied or Unknown
    IGA->>V: Read back account, group, entitlement
    V->>T: Query actual state
    T-->>V: Observed state
    V-->>IGA: Verified / Partial / Failed
    IGA-->>R: Remediation outcome with evidence
```

If a connector returns only HTTP 202 or an acknowledgment, do not assume access ceased immediately. For privileged access, check **sessions, access tokens, refresh tokens, API keys, and local accounts** where relevant.

### Partial Remediation

An entitlement might be removed from the IdP while a direct role persists in SaaS. Then:

- The review decision remains **REVOKE**.
- One child remediation may be **VERIFIED**.
- Another child remains **FAILED/UNKNOWN/PENDING_RETRY**.
- **Overall remediation cannot be declared complete** while mandatory targets remain unmet.

Assign an owner and SLA for each finding, including apps without automated connectors.

## 22. Race Conditions, New Events, and Stale Snapshots

Reviews often span multiple days. Meanwhile, employees may Mover, Leaver, receive new grants, or change managers. A snapshot valid at campaign start may become stale before the reviewer decides.

Example:

```text
Day 01: Campaign snapshots An's Sales access.
Day 02: HR emits Mover to Audit.
Day 03: IAM removes Sales role per JML.
Day 04: Reviewer opens stale snapshot and selects KEEP crm-editor.
Day 05: Workflow must NOT re-grant Sales role based on stale KEEP.
```

**KEEP certifies retaining reviewed access within valid scope and time**, not an unconditional GRANT. If the target already removed access due to Mover/Leaver, **never re-provision out-of-policy access from a stale decision**.

### Protecting with Versions and Revalidation

Before remediation or re-attestation:

1. Verify `identityId` and current HR/contractor status.
2. Compare the version/snapshot of the reviewed entitlement.
3. Check whether the role/permission remains in desired state.
4. Check whether grant sources/approvals remain valid.
5. Block stale decisions and require re-review on major changes.
6. Use idempotency keys and versioning/CAS when concurrent workers update state.
7. Audit events rejected or skipped as late arrivals.

**Never treat a callback from an older campaign as higher authority than a newer Leaver event.**

## 23. Never Auto-Revoke in Bulk When Data Is Incomplete

Suppose the CRM connector reads only 50% of users due to a pagination bug. The campaign might falsely show hundreds of employees “missing accounts” or “lacking roles.” If a pipeline uses partial data to bulk-revoke or bulk-reprovision, disruption risk is severe.

Distinguish:

- **NO_ACCESS:** Fully checked and confirmed absent.
- **UNKNOWN:** Insufficient data to conclude.
- **MAPPING_AMBIGUOUS:** Unclear which identity owns the target account.
- **STALE_SNAPSHOT:** Data fails freshness requirements.
- **CONFIRMED_EXCESS:** Evidence confirms access beyond desired state.

When data is incomplete, open a finding and investigate; **do not mark the review complete** and infer all access is valid or missing rights must be re-granted.

Conversely, **verified Leavers** still require risk-based blocking/revocation within SLA rather than being delayed indefinitely by an incomplete periodic campaign.

## 24. Audit Trail: Proving Who Decided and What the System Did

For auditing, retain:

| Evidence Category | Contents |
| --- | --- |
| **Scope** | Campaign, systems, users, entitlements, snapshot time, coverage |
| **Identity** | Identity ID, target account ID, mapping, and relationship source |
| **Decision** | Reviewer, role/authority, decision, rationale, timestamp |
| **Policy** | Rule version, SoD, review cadence, and exceptions |
| **Grant provenance** | Whether access came from role, group, request, direct grant, or JIT |
| **Remediation** | Operation ID, target, idempotency key, connector response |
| **Verification** | Target readback state, verifiedAt, effective access where required |
| **Exception** | Owner, approval, scope, expiry, re-review schedule |
| **Follow-up** | SLAs, escalations, open findings, corrective actions |

A **decision timestamp** differs from a **revocation timestamp** and a **verification timestamp**. For example, a reviewer chooses REVOKE at 10:00, the connector applies at 10:03, and by 10:20 API checks confirm the action is denied. Reports must reflect **20 minutes to verification**, not three minutes to API success.

### Sensitive Data in Audit Logs

Never log **passwords, access/refresh/ID tokens, session cookies, API keys, client secrets**, or full HR files in review logs. Reviewers’ visibility may differ from Security/IAM technical teams’ access. Protect logs via ACLs, encryption where appropriate, retention limits, and data minimization.

## 25. Metrics for Measuring User-Centric Review Quality

| KPI/Metric | Interpretation |
| --- | --- |
| **User coverage** | Share of in-scope identities with valid inventory and reviewers |
| **Application coverage** | How many critical systems/tenants actually produced data |
| **Review decision completion** | Share of items with valid decisions |
| **Remediation verification completion** | Share of revoke/modify decisions verified |
| **High-risk exceptions** | Sensitive entitlements retained under active exceptions |
| **Overdue reviews** | Items past SLA lacking authorized action |
| **Orphan/unknown identities** | Accounts lacking owners or reliable mappings |
| **Dormant privileged access** | Rarely used high privileges requiring explanation |
| **Privilege creep after Mover** | Legacy role access persisting after duty change |
| **Residual access after Leaver** | Accounts/sessions/tokens/rights still effective post-offboarding |
| **Direct grants outside catalog** | Out-of-governance access needing onboarding |
| **Confirmed SoD conflicts** | Conflicting entitlement combinations needing resolution |
| **Median/p95 revoke verification time** | Time from revoke decision to verified outcome evidence |
| **Reviewer fatigue indicators** | Items per reviewer, bulk KEEP rate, abnormally short review times |
| **Review reversals/appeals** | Wrong or context-poor decisions requiring correction |
| **Regrant after revoke** | Removed access unintentionally re-provisioned by another workflow |

**100% click completion does not prove 100% secure access.** Quality also depends on data coverage, reviewer independence, decision accuracy, and target remediation outcomes.

### Do Not Use “Inactivity” as a Sole Automated Revocation KPI

Rarely used access may be vital for DR/on-call or financial close. Use usage as **supporting evidence** to ask “is it needed?”, not a universal KEEP/REVOKE formula.

## 26. Comprehensive Scenario: One User Across Six Access Paths

Suppose An transfers from Sales to Audit on 01/11. In the month-end review campaign, inventory reveals:

| Item | Source | Old/New Purpose | Reviewer | Decision |
| --- | --- | --- | --- | --- |
| `employee-basic` | HR-based baseline | Still employed | Manager | KEEP |
| `crm-editor` | Old Sales group | No longer has Sales duties | Manager + CRM owner | REVOKE |
| `audit-reader` | Current IAM role | Needs audit read access | Manager + data owner | KEEP |
| `report-export-global` | Direct SaaS grant | Too broad compared to `org-17` | Data owner | MODIFY |
| `prod-operator` eligible | PAM | No new ops duties | Security | REVOKE |
| `local-admin` | Unmapped local account | Unclear provenance | IAM/target owner | ESCALATE |

### Step A — Manager Confirms Business Justification

The manager confirms An no longer has CRM duties, yet needs audit reports. The manager **does not unilaterally approve keeping `prod-operator`** without technical authority.

### Step B — App/Data Owner Inspects Details

The data owner sees `report-export-global` allows exporting every tenant, while An only needs `org-17`. Decision is **MODIFY**: grant the narrow scope and remove global export in a secure sequence.

### Step C — Security Handles Privileges

Security confirms PAM role `prod-operator` lacks justification and requires revocation. Workflows check eligible roles, active sessions, tokens/keys, and target paths—not just an IdP group.

### Step D — IAM Investigates the Local Account

Account `local-admin` cannot be confidently linked to an identity ID. **Do not delete or KEEP by guessing**; lock/block per risk policy if warranted, assign the target owner to verify, and preserve evidence.

### Step E — Post-Remediation Reconciliation

```text
Review decision:
  crm-editor           = REVOKE
  report-export-global = MODIFY
  prod-operator        = REVOKE
  local-admin          = ESCALATE

Observed after initial connector run:
  crm-editor           = REMOVED / VERIFIED
  report-export-global = STILL_PRESENT
  report-export-org17  = PRESENT
  prod-operator        = ELIGIBLE_REMOVED, ACTIVE_SESSION_UNKNOWN
  local-admin          = OWNER_UNCONFIRMED

Campaign conclusion:
  NOT FULLY REMEDIATED
  Open findings with owner, risk, next action and SLA
```

**Removing most rights is not enough to declare the campaign fully remediated.** Continue resolving the overbroad export right, PAM session state, and unverified local account. The UI may read “review decisions complete” while **remediation remains in progress**.

## 27. Orchestration Pseudocode Example

This snippet illustrates design thinking only, **not production code**:

```text
reviewIdentity(identityId, campaignId):
    identity = readTrustedIdentity(identityId)
    if identity.mappingAmbiguous:
        openFinding("IDENTITY_MAPPING_AMBIGUOUS")
        return

    inventory = collectAccountsRolesAndGrants(identityId)
    if not inventory.isCompleteAndFreshForPolicy:
        openFinding("INCOMPLETE_ACCESS_INVENTORY")
        return

    items = normalizeEntitlementsWithGrantProvenance(inventory)
    reviewers = resolveAuthorizedReviewers(identity, items)

    for each item in items:
        decision = obtainReviewerDecision(item, reviewers)
        verifyReviewerAuthorityAndDecisionScope(decision)
        recordImmutableDecision(decision)

        if decision == KEEP:
            requireSufficientBusinessJustification(item)
        else if decision == REVOKE or decision == MODIFY:
            enqueueRemediation(item, decision)
        else:
            openExceptionOrEscalation(item, decision)

processRemediation(item, decision):
    currentIdentity = readTrustedLifecycle(item.identityId)
    currentGrants = readTrustedGrantProvenance(item.identityId)
    desired = computeDesiredAccess(currentIdentity, currentGrants, policies)

    if decisionStaleOrContradictsCurrentJML(decision, currentIdentity):
        openFinding("STALE_REVIEW_DECISION")
        return

    operations = planSafeTargetChanges(item, decision, desired)
    dispatchIdempotently(operations)

    observed = readBackTargetEntitlements(item)
    if observed.incompleteOrStale:
        openFinding("TARGET_STATE_UNKNOWN")
        return

    verifyEntitlementAndEffectiveAccessWhenRequired(item, observed)
    markRemediationVerifiedOrPartial()

closeCampaign(campaignId):
    requireAllMandatoryDecisionsReviewed()
    requireRemediationsVerifiedOrApprovedExceptionsDocumented()
    requireOpenHighRiskFindingsHaveOwnersAndEscalation()
    produceCoverageAndAuditReport()
```

Production implementations must also handle **pagination, connector failures, IdP/SCIM latency, concurrent Mover/Leaver events, retries, tokens/sessions, targets lacking readback, SoD, approval expiry, and transaction boundaries**. SaaS targets cannot be assumed to mutate atomically in one call.

## 28. User-Centric Review Test Matrix

| Test Case | Expected Result |
| --- | --- |
| User holds multiple accounts across two apps | All mapped accounts appear in inventory |
| Username changes after Mover | No duplicate synthetic identity created |
| Nested group grants admin | Inherited permissions and provenance displayed |
| Direct entitlement exists outside IAM | Detected or flagged as a coverage gap |
| Manager lacks technical permission context | Escalated to app/data owner; no forced auto-certify |
| Reviewer attempts to review own sensitive access | Blocked when policy requires independent reviewer |
| Role still needed but scope too broad | MODIFY and verify scope reduction |
| Permission granted by two sources | Remove wrong grant; preserve valid basis |
| Stale role after Mover | REVOKE without waiting for periodic review if JML is effective |
| Leaver still has ACTIVE SaaS account | High-risk finding and offboarding remediation |
| Ambiguous local account mapping | UNKNOWN/ESCALATE; never mis-link |
| Ownerless workload | Finding and owner-resolution/decommission flow |
| Privileged role eligible yet inactive | Included in review |
| Old token still valid after role revocation | Do not mark effective revocation complete until addressed |
| Connector returns 202 | Do not treat as VERIFIED before readback |
| Snapshot missing pagination | Do not conclude “all access reviewed” |
| Stale KEEP on old snapshot after Leaver | Do not re-provision against JML |
| Revoke times out after dispatch | Read back before retry to prevent duplicate operations |
| Campaign 100% decided yet remediations open | Do not report all access resolved |
| Bulk KEEP of 200 items in seconds | Trigger review-fatigue/anomaly alert |
| Admin exception lacks expiry | Reject indefinite policy exceptions |
| App lacks connector | Manual remediation with owner and evidence |
| User holds multiple valid HR relationships | Determine basis per relationship; do not guess |
| Cross-app SoD | Conflict detected across combined effective access |

**Test suites should verify the entitlement list, reviewer decision, and target outcome.** Checkbox-only testing misses API authorization flaws and bypass paths.

## 29. User-Centric Review Implementation Checklist

1. Are **in-scope identities, systems, and entitlements** clearly defined for the campaign?
2. Are **stable identity IDs** and trusted account mappings established across HR/IAM/IdP/apps?
3. Does inventory cover **direct, group, inherited, role, local, PAM, and resource-level access** as appropriate?
4. Does each review row show **grant source, scope, target, risk, and snapshot time**?
5. Are high-risk rights assigned to qualified, authorized reviewers?
6. Is **self-certification** violating SoD blocked, with audited delegation?
7. Are KEEP, REVOKE, MODIFY, ESCALATE, NEEDS_INFO, and EXCEPTION clearly defined?
8. Are business need, duties, expiries, and least privilege checked rather than auto-approved?
9. Does review distinguish **assigned** from **effective access**, especially regarding sessions/tokens?
10. Are IdP/SSO/SCIM entitlements reconciled against direct app rights?
11. Do Movers trigger old-access checks and Leavers trigger offboarding without waiting for campaigns?
12. Are **remediation queued, applied, verified, partial, and failed** states tracked?
13. When multiple grant sources exist for one permission, does removal target the right basis?
14. Are **stale snapshots, late events, idempotency, duplicate callbacks, and UNKNOWN** states handled?
15. Do service accounts have distinct owners, purposes, API scopes, and credential lifecycles?
16. Are **decisions, actors, policy versions, target outcomes, and verifiedAt** audited without secrets?
17. Do reports separate **review completion**, **remediation completion**, and **risk exposure**?
18. Are dormant privileges carefully evaluated before keeping or removing?
19. Are owners and SLAs assigned to orphaned access, exceptions, and open findings?
20. Are unauthorized actions verified as blocked at the PEP/API post-remediation when needed?

## 30. Self-Check Questions

**Q1.** How does “user-centric review” differ from application-centric review?

**Answer:** User-centric review aggregates **all rights of one identity across multiple systems** against current duties. Application-centric review focuses on **who holds access within a single application**. Both perspectives complement each other.

**Q2.** A manager selects REVOKE on `crm-editor`. Can we immediately record the right as revoked?

**Answer:** No. That is only the **review decision**. Target remediation must execute and state must be verified, especially if other grant paths exist.

**Q3.** Why can reading only IdP groups miss user access?

**Answer:** A user may hold **direct application roles, local accounts, resource-level shares, nested groups, PAM grants, or independent credentials**. Inventory requires real coverage.

**Q4.** Should a PAM admin role that is “eligible but not yet activated” be reviewed?

**Answer:** Yes. Eligibility represents the **capability to activate privileges** under conditions, so need, scope, and ownership must be evaluated and distinguished from active roles.

**Q5.** Why can we not revoke all access solely based on “last used = never”?

**Answer:** Telemetry may be incomplete; access may serve DR, on-call, or rare tasks. It is an **investigation signal**, not sole justification. Reviewers must verify purpose and dependencies.

**Q6.** An transfers from Sales to Audit. Should we wait until next quarter’s review campaign to remove Sales access?

**Answer:** No. Mover workflows must **revoke access upon effective change**. Periodic review serves to verify and catch leftovers.

**Q7.** A manager clicked Keep on an old snapshot, but the employee subsequently became a Leaver. Should the workflow re-grant access?

**Answer:** No. Check **current JML state** and reject policy-violating actions; never treat an old KEEP as an unconditional GRANT.

**Q8.** A campaign has 100% reviewer decisions, yet 10% of REVOKEs are waiting on connectors. Is remediation complete?

**Answer:** No. **Decision completion** differs from **remediation verification completion**. Campaigns must disclose open rights, owners, SLAs, and risk.

**Q9.** Someone is both a contractor on project A and a partner on project B. Must ending contract A delete all access?

**Answer:** Never guess. Trace provenance per **relationship**, revoke A-scoped access, and review independent B access per policy.

**Q10.** Why is `reports.read` harder to revoke when granted by two sources?

**Answer:** Revoking one grant may **leave effective permission intact** if the second grant remains valid. Desired state must be recomputed, provenance checked, and paths handled per review intent.

## Conclusion

**User-centric access review re-certifies all permissions of an identity against current duties and relationships.** Its strength lies in revealing **cross-system privilege accumulation, direct grants, nested groups, privileged accounts, and temporary exceptions**—issues easily missed when reviewing a single role in isolation. A trustworthy process requires **an inventory with clear coverage and freshness, stable identity mapping, authorized reviewers, justified decisions, provenance-aware remediation, and target verification evidence**. It integrates with **IdP, SSO, SCIM, RBAC/ABAC, PAM, workload identities, and reconciliation**, without replacing PEP/API authorization or event-driven revocation. Across **Joiner–Mover–Leaver**, user-centric reviews validate baseline access at onboarding, uncover legacy rights after role changes, and inspect residual access at offboarding—supporting **least privilege, SoD, and explainable audits**.
