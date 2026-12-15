# Defining Access Reviews in IAM Program Design

In an **Identity and Access Management (IAM)** program, granting the right permissions when an employee joins does not guarantee those permissions remain valid six months later. Users change roles, leave projects, reach contract end, or receive special privileges for an incident that nobody ever revokes. Therefore, IAM needs a **review (access review, recertification)** mechanism to periodically or event-driven verify that **existing accounts and permissions still have a valid business justification, owner, and scope**.

This lesson belongs to the **IAM Program Design** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. The topic ties directly to the **Joiner–Mover–Leaver (JML)** lifecycle, identity sources, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and the goal of reducing residual access.

A review cycle is considered useful when it uncovers unneeded permissions **and remediation decisions are executed and verified in target systems**. Merely sending a spreadsheet to managers and collecting hundreds of "Keep access" clicks does not prove the system has controlled risk.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **access review**, approval, access request, JML automation, access certification, and reconciliation.
2. Define subjects, scopes, timing, reviewers, and decision evidence for each review cycle.
3. Design a **review matrix** by account type, privilege level, resource sensitivity, access duration, and lifecycle source.
4. Inventory **effective access** across roles, nested groups, direct grants, local accounts, and tenant scopes.
5. Standardize outcomes **Keep / Revoke / Modify / Investigate / Exception**, along with justifications and execution workflows.
6. Connect reviews with Mover, Leaver, contract end, service accounts, SoD, and time-bound privileged access.
7. Test and measure **review completion, remediation completion, residual access, exceptions, and evidence accuracy**.

## 2. What Is a Review in IAM?

An **access review** is the activity of inspecting existing accounts, roles, entitlements, or access relationships so an authorized person or team can confirm whether they **remain appropriate for current job duties, identity relationships, policies, and risk**.

**Access certification / recertification** emphasizes the outcome of certifying that access is permitted to continue. In some tools, access review and certification are used almost interchangeably. Focus on actual meaning and evidence rather than UI labels.

| Activity | Primary Question | Timing |
|---|---|---|
| **Identity verification** | Has this identity or relationship been verified? | When creating/updating identities and when discrepancies arise. |
| **Access request + approval** | Should a new permission or extension be granted? | Before granting or expanding access. |
| **Provisioning** | Have accounts/permissions been created, modified, or revoked at the target? | After JML events or approved decisions. |
| **Access review / certification** | Is **existing** access still necessary and backed by a valid owner? | On a schedule or triggered by events. |
| **Reconciliation** | Does account/permission state at the target match desired state? | Continuously or periodically, including post-review. |
| **Runtime authorization** | Is the current action permitted on this resource right now? | At the moment an API/application processes a request. |
| **Audit** | Who decided what, based on which data, and what was the execution outcome? | Throughout the entire process. |

**Reviews do not replace Leaver.** If HRIS has confirmed an employee resigned, permissions must be revoked per policy and effective time. Never wait until next quarter's review or ask a manager to "confirm whether to delete permissions" to delay mandatory action.

**Reviews also do not mean checking only IdP accounts.** Someone may sign in via SSO while still holding direct grants in SaaS, cloud, databases, or local accounts. To evaluate accurately, reviewers must see **effective permissions and grant provenance** within their scope of accountability.

## 3. Why Define Reviews at the Program Design Stage?

An IAM system may handle Joiner well yet easily accumulate entitlements across multiple Movers:

- Someone moving from Finance to Engineering still retains groups for viewing financial data.
- A contractor's account is extended, yet the new contract scope is narrower.
- A project member finishes their task, yet a temporary role had no expiration date.
- An administrative privilege was granted directly in cloud, outside the role catalog.
- A service account for a decommissioned system still has active credentials and permissions.
- An approver leaves the company, leaving the unit's permissions without a certifier.

Review design uncovers these issues, assigns accountable owners, and produces **actionable outputs**. Reviews need plans both **at decision time** and **after decisions**, especially for revoking or modifying permissions.

### Three Questions That Must Be Answered

1. **What is being reviewed?** Which accounts, role assignments, actual permissions, group memberships, data scopes, non-human accounts, or policies?
2. **Who can decide?** Managers confirm job need; application or data owners confirm scope and risk; service owners confirm the workload still needs access.
3. **What happens once decided?** Conditionally keep, revoke, reduce scope, extend with time bounds, open an investigation, or grant an exception; actions require an owner, deadline, and readback evidence.

## 4. Defining Review Subjects and Scope

Reviews often must go deeper than an account inventory. One account may carry multiple entitlements from various grant sources valid across different tenants. Therefore, decision targets should be clearly identified.

| Review Subject | Example | What to Examine |
|---|---|---|
| **Identity / relationship** | Employee `EMP-1042`, contractor `CTR-308` | Is the relationship still valid, with a valid sponsor and expiration date? |
| **Account** | `(crm, tenant-vn, nativeUser-77)` | Is this account still needed, linked to the right subject, and capable of standalone sign-in? |
| **Role assignment** | `FINANCE_ANALYST` assigned to user in tenant VN | Does it still match function, scope, and approval? |
| **Technical entitlement** | Group `grp-finance-read`, DB SELECT privilege | Does permission exceed need, or is it a direct grant outside the role catalog? |
| **Privileged access** | Cloud administrator, PAM role | Is standing privilege needed, did a JIT session expire, are SoD and logging intact? |
| **Application / data scope** | Report export permission in tenant SG | Does the data/resource match the right tenant and job scope? |
| **Non-human identity** | Service principal or CI/CD bot | Is the workload still active, owner valid, and permissions/credentials still needed? |
| **Shared / break-glass account** | Admin recovery account | Does it have an owner, access controls, usage logs, and drill records? |
| **External access** | Vendor/partner granted permissions | Are the contract and sponsorship still active? |

### Distinguishing Account Scope and Review Scope

**Account scope** defines which accounts IAM is responsible for governing. **Review scope** defines which specific subjects, in which cycle, are certified by whom and under what criteria. Review scope in a single campaign can be narrower than total account scope, yet there must be an **overall coverage plan** without leaving indefinitely ungoverned zones.

For example, an organization has three SaaS tenants. If a campaign only shows reviewers permissions in tenant VN, the report must explicitly state **tenant SG and production-admin are covered in another campaign**. Never label that result as "all application permissions reviewed."

### Multiple Sources Granting the Same Permission

A person might receive the `report:read` entitlement from both `FINANCE_ANALYST` and an active project assignment. If a reviewer removes the first role, the system must check whether the effective entitlement still has another valid grant source. Never mistakenly strip still-needed permissions; nor consider the entitlement resolved while an out-of-policy direct grant remains.

Manage **grant provenance** — the origin of each permission: birthright policy, business role, approved request, manual grant, nested group, cloud IAM role, or resource sharing mechanism.

## 5. Risk-Based Review Design Matrix

No single cadence fits all accounts. Determine **risk tier**, frequency, and accountable parties, while distinguishing periodic reviews from automated JML actions.

| Permission Group | Risk Signal | Appropriate Reviewer | Suggested Timing |
|---|---|---|---|
| Employee baseline roles | Routine, low-sensitivity access | Role owner or IAM per policy | Periodically or when role policy changes. |
| Business roles | View/edit data per job function | Manager + application owner per policy | Upon Mover and on approved cadence. |
| Sensitive data | Data export, cross-tenant access, high classification | Data owner with scoped authority | Shorter cadence; when changing projects or data scope. |
| Production / privileged access | Critical system impact, security policy edits | Independent privileged / resource owner | More frequently; after elevation or risk events. |
| Contractors / partners | Expiring relationships or changing sponsors | Contract sponsor + resource owner | Aligned with contract, scope changes, and periodic review. |
| Service / workload accounts | Broad static permissions, vanished owner, old keys | Service owner + resource owner | On deployment/retirement, owner change, and risk cadence. |
| Shared / break-glass | Weak individual attribution, high risk | Security owner and infrastructure owner | Periodically, after use, and after custodian changes. |
| Orphan accounts | Unidentifiable identity or owner | Security/IAM + system owner | Priority investigation; do not wait for annual cycles. |

Cadences such as **monthly, quarterly, or semi-annual** are options for an organization to weigh, not universal mandates for every system. For instance, an enterprise may choose **quarterly** for production admin access and **semi-annually** for low-risk internal roles; choices must reflect data sensitivity, staff turnover velocity, revocation capability, and actual obligations.

**Risk-based review** does not mean low-risk access stays forever. It means allocating effort and verification evidence proportionate to potential impact, while every permission retains an owner, drift detection, and a scheduled review point.

## 6. Review Types and Trigger Events

### 6.1. Periodic Certification

A periodic campaign locks scope at a specific point in time, captures an entitlement snapshot, and assigns items to reviewers. Typically used to detect accumulated privileges, unused permissions, or permissions drifted from job duties.

For example, every quarterly review cycle, Security sends the production cloud admin list so resource owners confirm business justification, duration, SoD, and JIT controls.

### 6.2. Event-Triggered Review

Instead of waiting for quarter-end, changes can trigger immediate evaluation:

- **Mover:** change of department, title, manager, project, tenant, or contract scope.
- **Leaver / contract ended:** mandatory revocation; supplementary review to locate local accounts, special rights, and residual access.
- **Rehire:** re-examine current permissions; do not auto-restore all previous privileges.
- **Resource ownership changed:** data/resource changes owner or sensitivity classification.
- **Service owner changed / workload retired:** review non-human accounts, credentials, and roles.
- **Role/policy mapping changed:** changing a role's entitlements may expand permissions for everyone holding it.
- **Security incident / exception expiry:** inspect remaining permissions after an incident or exception.
- **Dormancy / drift detected:** inactive accounts, direct grants, or actual state differing from desired state.

**One event can trigger both automated actions and reviews.** For example, if Mover invalidates eligibility for a Finance role, the role must be revoked per policy; reviewers evaluate special grants that cannot be inferred automatically, rather than using review to delay revoking clearly expired access.

### 6.3. Review on Extension Requests or Task Completion

Project permissions or elevation sessions should carry `effectiveUntil`/expiry. At expiration, policy must revoke by default per approved conditions; reviewers or approvers only decide **whether to extend based on renewed need**.

For example, an account receives a two-hour admin role for incident recovery. Access must end on schedule even if an approver has not yet responded to an extension request.

## 7. Selecting Authorized Reviewers

Reviewers must be capable of answering **why access is still needed** and taking accountability within the proper scope. Routing all permissions to direct managers forces them to certify technical or data permissions they do not understand.

| Reviewer | Suitable When | Limitations to Address |
|---|---|---|
| **Line manager** | Confirming duties, position, project, and employee business need. | May not understand application permissions or sensitive data. |
| **Application owner** | Checking native roles, local accounts, special rights inside the app. | Cannot independently validate HR relationship status. |
| **Data owner** | Confirming data purpose and scope, tenant, and classification. | Needs accurate owner sources and decision rights within the tenant. |
| **Privileged / security owner** | Certifying admin privileges, SoD, PAM/JIT, exceptions. | Must be independent of the beneficiary when policy requires. |
| **Contract sponsor** | Confirming contractor/partner still has assignments, duration, and scope. | Must not extend access beyond contract or approve in place of data owners. |
| **Service owner** | Confirming workload is active, purpose, owner, and technical permission needs. | Must cross-check resource owners for sensitive production access. |
| **IGA / IAM reviewer** | Reviewing data quality, orphans, policy drift, and evidence. | Does not arbitrarily substitute for business owners lacking authority. |

### Separating Accountability and Preventing Self-Certification

**Self-certification** (users approving their own access) creates conflicts of interest, especially for sensitive access. Policy must specify:

1. Which subjects are permitted to review this permission tier?
2. Is the reviewer also the access holder, requester, or beneficiary?
3. Are two independent opinions needed: manager confirming business need and data owner confirming scope?
4. Do delegates match the required scope, permission tier, and delegation window?
5. When an approver/reviewer leaves or owner data is missing, whom does it route to?

Never silently route to an arbitrary team member or auto-mark `KEEP` when a reviewer fails to respond. Missing authority cases must follow controlled escalation channels.

## 8. Data Reviewers Need to Decide

A review campaign should not export a bare list of usernames and cryptic group names. Reviewers need **business context**, scope, and risk tier.

| Data to Display | Purpose |
|---|---|
| `identityId`, relationship type, and status | Know who actually owns the access and whether the relationship is active. |
| `sourceSystem`, `sourceRecordId` | Ability to verify status against authoritative systems. |
| `targetSystemId`, `tenantId`, `nativeAccountId` | Know where permissions exist; avoid conflating accounts across tenants. |
| `entitlementId`, permission description, and resource scope | Understand what data can actually be read/modified/exported. |
| `roleId` and `grantProvenance` | Identify whether access came from a role, request, nested group, or direct grant. |
| `grantedAt`, `lastReviewedAt`, `effectiveUntil` | Assess grant age and validity. |
| `lastUsedAt` or reliable usage metrics | Support analysis without autonomously deciding ongoing need. |
| `managerId`, `projectId`, `serviceOwnerId` | Verify accountability and related work. |
| `riskTier`, SoD/drift flags | Prioritize review of privileged access or suspected drift. |
| `approvalRef`, `policyVersion` | Trace back to the prior granting decision. |
| `snapshotAt`, `observedAt` | Know how fresh the data is and whether re-verification is needed. |

**Role names are not permission descriptions.** If a reviewer sees only `GRP-6742`, they can hardly tell whether it grants report viewing or full customer account administration. The role catalog and entitlement catalog must translate technical names into affected actions and data.

### Data Quality Matters

- Avoid matching accounts by email/username if systems provide stable native IDs.
- Do not infer that `lastUsedAt=null` definitely means unused access; the application might simply not collect usage logs.
- For infrequently used yet critical project access, owners must explain periodic operational needs.
- Distinguish **assigned** permissions from **effective** permissions after group inheritance, cloud policies, and ABAC limits.
- Snapshots can grow stale during a campaign; execution steps must re-check current state and latest provenance.

## 9. Review Workflow from Snapshot to Remediation

~~~mermaid
flowchart TD
    A["Define scope / risk / campaign owner"] --> B["Collect actual account + permission state"]
    B --> C["Correlate identity / owner / grant provenance"]
    C --> D["Create snapshot + review items"]
    D --> E["Assign authorized reviewers"]
    E --> F{"Reviewer decides"}
    F -- "Keep" --> G["Record rationale, next review deadline"]
    F -- "Revoke / Modify" --> H["Revalidate identity, scope, SoD, and current grants"]
    F -- "Investigate" --> I["Investigate owner / source / drift"]
    F -- "Exception" --> J["Check exception approval and compensating controls"]
    I --> F
    J --> H
    H --> K["Dispatch actions to IdP / SCIM / API / PAM / manual"]
    K --> L["Read back permission state at target system"]
    L --> M{"Permissions match desired state?"}
    M -- "No" --> N["Retry / incident / escalation / owner"]
    N --> L
    M -- "Yes" --> O["Close remediation + audit evidence"]
    G --> P["Summarize campaign and next cycle"]
    O --> P
~~~

A workflow may track many states, yet must separate **review decision** from **remediation result**. For instance, a reviewer selects `REVOKE`, while SaaS returns an error. Do not report `COMPLETED` simply because the decision was saved.

### States to Track Separately

**Campaign / review item:**

~~~text
SCHEDULED -> SNAPSHOTTED -> ASSIGNED -> IN_REVIEW
                                       |-> KEEP_DECIDED
                                       |-> REVOKE_DECIDED
                                       |-> MODIFY_DECIDED
                                       |-> INVESTIGATE
                                       |-> EXCEPTION_REVIEW
                                       |-> ESCALATED / OVERDUE
~~~

**Remediation:**

~~~text
NOT_REQUIRED
OR
PLANNED -> DISPATCHED -> IN_PROGRESS -> CONFIRMED
                                  |-> FAILED -> RETRYING
                                  |-> EXCEPTION / MANUAL_VERIFICATION
~~~

A campaign is only **remediation-complete** once all mandatory actions are verified or unresolved exceptions are accurately documented under approved closing criteria. If an entitlement lingers in an application, reports must explicitly mark it **unresolved**, even after the campaign deadline passes.

## 10. Review Decisions and Corresponding Actions

| Decision | Business Meaning | Required Action / Evidence |
|---|---|---|
| **KEEP** | Permission remains necessary within the described scope. | Store rationale, reviewer, timestamp, evidence; track expiry or next review cycle. |
| **REVOKE** | No valid basis remains to retain access. | Issue revocation command for exact grant/entitlement; verify at target. |
| **MODIFY / REDUCE** | Only partial permissions or narrower scope are needed. | Plan revocation of excess and grant of needed scope per policy; check SoD. |
| **INVESTIGATE** | Insufficient data or missing owner to decide. | Open case with owner, risk tier, and SLA; optionally restrict access per policy. |
| **EXCEPTION** | Temporarily retain anomalous access with approved justification. | Risk-accepting authority, compensating controls, expiry, post-review schedule, and evidence. |
| **DELEGATE / REASSIGN** | Current reviewer lacks authority. | Route to authorized person; do not count as an access decision. |

**KEEP is not "approve everything this person has."** Decisions must bind to `reviewItemId`, target entitlement or account, scope, and snapshot version. When a reviewer keeps read access in tenant VN, never use that decision to legitimize export rights in tenant SG.

### When a Reviewer Selects Revoke Yet Access Comes from Multiple Sources

Suppose `report:read` is granted both by `FINANCE_ANALYST` and by `PROJECT_A_REVIEWER`. The reviewer concludes the Finance role is no longer valid after a Mover event. IAM must:

1. Identify the exact grant the reviewer is deciding on.
2. Revoke the role or assignment lacking a valid justification.
3. Re-evaluate **effective access** from remaining grants.
4. If the permission persists due to another valid grant, record evidence and keep governing that grant.
5. If an ungrounded direct grant persists, create a separate finding; do not mark the entire risk resolved.

Never blindly send "remove native group" if doing so strips entitlements shared by other valid roles. Permission modeling and ownership granularity must be accurate enough to prevent collateral breakage.

## 11. Designing Reviews Within Joiner–Mover–Leaver

### Joiner — Checking Initial Access Grants

When an employee joins, the system evaluates identity status, account scope, birthright policies, and roles requiring approval. Reviews are generally **not used to replace pre-grant request approvals**. However, **post-onboarding checks** can detect grants exceeding baseline, permissions cloned from predecessors, or overly broad application roles.

For example, a new hire needs only internal portal and work management accounts. If a direct grant to export all financial data is found, anomaly review should trigger `REVOKE` or investigate the grant's basis.

### Mover — Mechanism to Curb Privilege Creep

When someone changes job roles, IAM policy must recalculate desired roles from HRIS and valid approvals:

~~~text
desired = evaluateAuthoritativeIdentityAndActivePolicies(identity)
actual  = observeEffectiveAccessAcrossTargets(identity)

mandatoryRevocations = invalidOrExpiredGrants(actual, desired)
executeRequiredRevocations(mandatoryRevocations)

reviewCandidates = exceptionalOrAmbiguousGrants(actual, desired)
assignToAuthorizedReviewers(reviewCandidates)
trackAndVerifyAllRemediations()
~~~

Mandatory revocation of invalidated entitlements must follow effective timing, **without waiting for a reviewer to click a button**. Reviews address cases still dependent on business context—such as project roles granted outside standard catalogs or sensitive access needing owner recertification.

For example, transferring Finance → Engineering: baseline Finance roles can be removed by policy, while read access to a transition-project report must have its scope and duration verified by the data owner if permitted.

### Leaver — Revoke First, Then Reconcile Residual Access

When HRIS/VMS confirms relationship end, IAM revokes access per JML policy. Here, review acts as **verification and drift investigation**:

- Are there local accounts, privileged accounts, or tokens unlinked to the IdP?
- Were SaaS groups removed while direct sharing permissions remained?
- Does access linger due to connector errors, misattributed service accounts, or missed tenants?
- Are pending review/access requests open that must be cancelled because the beneficiary left?

**Never use a review to ask "should we keep Leaver's access?"** once authoritative sources and policies have determined access must end. If legal retention of records/data is required, retention does not mean maintaining login capability.

### Rehires and Relationship Type Changes

A former employee may return as a contractor. Reviews must distinguish the **old relationship** from the **new relationship**, sources, and effective dates; do not default to keeping roles, approvals, or exceptions from prior employment. Accounts may be technically reused if policy permits, yet entitlements must be re-verified for the current relationship.

## 12. Reviewing Service Accounts, Workloads, and Shared Accounts

You cannot ask a service account "do you still need this access?" the way you ask an employee. Reviews must be assigned to the **service owner** and **resource owner**, backed by evidence from the service catalog, CI/CD, and operational environments.

### Sample Questions for Non-Human Identities

| Question | Expected Evidence |
|---|---|
| Is the workload/service still active? | `serviceId`, deployment status, owner, change tickets. |
| What function uses this permission? | Job/workload, resources, actions, and scope. |
| Can privileges be reduced or split? | Active permissions, least-privilege policy, environment tier. |
| How are credentials managed? | Workload identity type, token/key/certificate, owner, and rotation schedule. |
| Are there duplicate accounts or credentials? | Inventory and links to workloads/tenants. |
| What happens if the owner resigns? | Transfer workflow, inspection of person-bound credentials, and new owner review. |
| Has the service been retired? | Event from service catalog/orchestration and revocation proof at targets. |

If the engineer who created a CI/CD robot resigns, reviewers must confirm the successor owner and evaluate permissions/credentials. **Never auto-delete a robot still serving production just because its personal owner resigned**, yet also never leave permissions indefinitely without an identified service owner.

### Shared and Break-Glass Accounts

Shared accounts must justify why they exist, who can use them, how individual attribution is logged, credential protection, and migration plans to individual accounts where feasible. Break-glass accounts must verify recovery capability, special rights, secret custody, usage alerts, and post-event credential rotation.

When an authorized break-glass custodian leaves the organization, update authorized custodians/credentials per policy while maintaining designed recovery capability. Routine reviews should not mass-disable emergency accounts that serve as the sole recovery path.

## 13. An Auditable Review Campaign Model

### Campaign Configuration Contract

~~~yaml
# Illustrative example, not a mandatory schema of a specific IAM product.
campaign:
  id: review-privileged-prod-q4
  name: Production Privileged Access Review
  ownerTeam: IdentityGovernance
  scope:
    environments: [production]
    accountTypes: [PRIVILEGED_USER, SERVICE_ACCOUNT]
    includeDirectGrants: true
    includeNestedGroups: true
    includeLocalAccounts: true
    systems:
      - cloud-prod
      - database-prod
  reviewPolicy:
    riskTier: HIGH
    reviewerAuthorities:
      - RESOURCE_OWNER
      - SERVICE_OWNER_FOR_WORKLOAD
    forbidSelfCertification: true
    allowKeepWithoutReason: false
    overdueAction: ESCALATE
  schedule:
    snapshotAt: "2026-10-01T00:00:00Z"
    decisionDueAt: "2026-10-15T17:00:00Z"
    remediationDueAt: "2026-10-22T17:00:00Z"
  completion:
    requireTargetReadback: true
    trackUnresolvedExceptions: true
~~~

Timestamps, systems, and cadences are illustrative; select them based on organizational risk and schedules. Clearly separate the **reviewer decision deadline** from the **remediation completion deadline**. When reviewers do not respond, `overdueAction: ESCALATE` must never mean auto-certifying access retention.

### Review Item Data

~~~json
{
  "campaignId": "review-privileged-prod-q4",
  "reviewItemId": "ri-8042",
  "subject": {
    "identityId": "idn-1042",
    "identityType": "EMPLOYEE",
    "source": "HRIS",
    "sourceRecordId": "EMP-1042"
  },
  "account": {
    "systemId": "cloud-prod",
    "tenantId": "production",
    "nativeAccountId": "user-9120"
  },
  "access": {
    "entitlementId": "prod-iam-admin",
    "scope": "project/reporting",
    "grantProvenance": "approved-request/ar-773",
    "grantedAt": "2026-08-10T12:00:00Z",
    "effectiveUntil": "2026-09-10T12:00:00Z"
  },
  "observedAt": "2026-10-01T00:00:00Z",
  "riskTier": "CRITICAL",
  "reviewer": {
    "identityId": "idn-2001",
    "authority": "RESOURCE_OWNER"
  },
  "decision": "PENDING",
  "remediation": "NOT_STARTED"
}
~~~

This example shows a privileged entitlement that is **already expired yet still exists at the target**. The review must flag high risk while the system initiates **revocation per expiry/JML policy** instead of waiting for reviewer feedback. A review item is evidence of drift and remediation progress; it does not authorize continued usage.

### Sample Decision Record

~~~json
{
  "reviewItemId": "ri-8042",
  "decision": "REVOKE",
  "reasonCode": "ACCESS_EXPIRED",
  "reviewerIdentityId": "idn-2001",
  "reviewedAt": "2026-10-02T09:10:00Z",
  "snapshotVersion": 18,
  "remediation": {
    "actionId": "act-9810",
    "state": "CONFIRMED",
    "targetObservedState": "ENTITLEMENT_ABSENT",
    "verifiedAt": "2026-10-02T09:11:30Z"
  }
}
~~~

This is illustrative data. When readback fails, never populate `CONFIRMED` solely because the connector returned HTTP 200; inspect actual entitlements or policy-accepted manual evidence.

## 14. Reconciliation, Retries, and Handling Mid-Campaign Changes

Campaigns often span multiple days. Meanwhile, identities may Mover or Leaver, roles may change, or grants may be reissued. Workflows must **verify current data at decision time and execution time**.

~~~text
applyReviewDecision(reviewItem, decision):
    verifyReviewerAuthority(reviewItem, decision.reviewer)
    verifyDecisionMatchesItemAndSnapshot(reviewItem, decision)
    current = loadAuthoritativeIdentityAndTargetGrants(reviewItem)

    if current.subjectIsTerminated:
        ensureMandatoryLeaverRevocation(current)
        recordReviewAsSupersededByLifecycleAction()
        return

    if current.grantChangedSinceSnapshot:
        reconcileOrRequireFreshReview(current, decision)
        return

    if decision == KEEP:
        requireBusinessReasonAndValidPolicy(current)
        recordCertificationEvidence()
        return

    if decision == REVOKE:
        planRemovalOfReviewedGrant(current)
        enqueueIdempotentRevocationAction()
        verifyObservedTargetState()
        recordRemediationEvidence()
        return

    if decision == MODIFY:
        requireApprovedNewScopeAndSodChecks()
        applyAndVerifyLeastPrivilegeChange()
        return

    openInvestigationOrAuthorizedException()
~~~

This pseudocode expresses safety checks, not runnable code. When permissions come from multiple sources, "remove reviewed grant" must respect the target system's native mechanisms. If the user still retains the entitlement from another valid source, do not claim all effective access is gone; record exact outcomes and rationale.

### Three Common Synchronization Issues

**1. Permission deleted before reviewer decides.** The reviewer clicks `KEEP` based on an old snapshot. The system must not re-grant permissions already revoked by Leaver or SoD; invalidate/re-reconcile instead.

**2. Permission scope changed.** Reviewing VN tenant access cannot apply to an SG tenant entitlement created post-snapshot. Mark the old item altered and generate a new review item if needed.

**3. Connector failed.** The reviewer chooses `REVOKE`, yet the SaaS API fails to update. Keep remediation in `FAILED`/`RETRYING`, assign an owner, escalate, and re-verify state. Distinguish **decision completed** from **revocation confirmed**.

### Technical Rules to Enforce

- Snapshots, review items, and remediation commands carry stable IDs/versions.
- Review decisions are recorded with reviewer identity and timestamp, preventing silent retroactive history edits.
- Retries use idempotency keys, avoiding duplicate requests or re-granting revoked access.
- Desired state records and target readback observations are kept separate.
- Propagate correlation IDs from campaign → review item → action → target evidence.
- Check dependencies and entitlement scopes before revoking to avoid unintended impact.
- Mandatory revocations from JML, SoD, or expiry take priority without waiting for campaigns.

## 15. Practical Review Scenarios

### Scenario A — Mover Still Holding Old Role

HRIS shows an employee moved Finance → Engineering earlier in the month. IAM observes `FINANCE_ANALYST` and report-viewing entitlements still active in the application.

**Handling:** if policy restricts the role to Finance, revoke via the Mover event; review confirms the cause, uncovers out-of-band grants, and saves app removal proof. If the employee retains an independent approved project assignment, inspect its specific scope rather than deleting all similarly named rights.

### Scenario B — Contractor Account Active Post-Contract

VMS reports the contract expired; SaaS still lists the account `ACTIVE`. The sponsor ignores recertification prompts.

**Handling:** do not default to `KEEP` on timeout. Trigger Leaver and revoke per authoritative source, check SaaS data, and log an incident/exception if errors occur. The sponsor may supply a renewed contract, yet cannot override current relationship evidence merely by clicking a review screen option.

### Scenario C — Privileged Role with No Recent Use

A cloud admin privilege shows no usage for six months in available logs, yet the owner states it is needed for emergency recovery.

**Handling:** assess whether this is truly break-glass with protection/drills, or unnecessary standing privilege. If needed for recovery, replace with a dedicated governed break-glass account or PAM/JIT workflow with an owner, test evidence, and independent review cycle.

### Scenario D — Ownerless Service Account

A data-sync robot keeps running; the engineer previously listed as owner has left. The review snapshot lacks an authorized certifier.

**Handling:** mark `INVESTIGATE` prioritized by privilege tier. Locate a service owner via catalog/ops teams, verify ongoing workload need, transfer ownership, and review credentials/rotation. Do not auto-approve merely because the robot is running; nor arbitrarily kill a production workload without a safe plan.

### Scenario E — Manager Keeps Everything in Seconds

A reviewer receives 200 entitlements and bulk-clicks `KEEP` without justification, including cross-tenant sensitive data access.

**Handling:** require justification for high-risk privileges, display permission descriptions and scopes, verify reviewer authority, and route anomalies to quality review. Policies may apply thresholds and secondary confirmation; do not judge a decision wrong solely by elapsed seconds, yet verify via actual permissions and evidence.

## 16. Testing Review Designs

Test cases must cover **data, decisions, authority, actions, and evidence**:

| Test Case | Input | Expected Outcome |
|---|---|---|
| 1. Valid role | Employee still in right job, role, and scope | Authorized reviewer chooses `KEEP` with rationale; records next review. |
| 2. Mover lost eligibility | Transferred departments, old SaaS entitlement remains | Mandatory revocation; target state confirmed. |
| 3. Leaver mid-campaign | HRIS confirms `TERMINATED` while review is open | Disallow `KEEP` restoring access; track deprovisioning. |
| 4. Local account | No IdP account, yet standalone ERP account exists | Included in scope, assigned owner, and verified/revoked with proof. |
| 5. Direct cloud grant | Entitlement not from role catalog | Shows grant provenance, proper reviewer, investigates/justifies or revokes. |
| 6. Nested groups | User gets access via parent/child group | Displays effective access; handles relationships accurately on group edits. |
| 7. Two grants for same entitlement | One source revoked, another remains valid | Removes exact grant without breaking other valid access; audits effective permissions accurately. |
| 8. Wrong tenant | Reviewer holds VN authority, item is in SG | Blocks decision and routes to authorized reviewer. |
| 9. Self-certification | User is both beneficiary and reviewer of special access | Blocks self-certification per policy; routes to independent reviewer. |
| 10. Overdue review | Reviewer misses due date | Escalate/investigate; never auto-`KEEP`. |
| 11. Expired privileged role | Expiry passed, account retains privilege | Revoke per policy; campaign logs drift and evidence. |
| 12. Service owner leaves | Workload runs, owner invalid | Open investigation/owner transfer and credential review; manage risk. |
| 13. Stale snapshot | Grant changed after reviewer opened item | Revalidate, invalidate, or require review on fresh data. |
| 14. Unresponsive connector | Reviewer picks `REVOKE`, yet API errors | Remediation incomplete; controlled retries, alerts, and tracking. |
| 15. HTTP success, target unchanged | SCIM returns success, permission persists | Never mark `CONFIRMED`; continue reconciling. |
| 16. Modify to reduce access | Reviewer requests read-only instead of admin | Check policy/SoD, remove excess privileges, and verify new scope. |
| 17. Expired exception | Exception expiry passed | Trigger remediation/revocation per policy; no silent renewal. |
| 18. Missing `lastUsedAt` | System lacks access log collection | Display missing data; do not infer unused and auto-delete. |

Testing only review-item status is insufficient. For `REVOKE` or `MODIFY`, verify **exact entitlement, exact system/tenant, exact native account**, and zero out-of-scope grants/revocations.

## 17. Measuring Review Quality

**Decision response rate** is not equal to **rate of wrong access fixed**. Measure separately:

| Metric | Formula / Meaning |
|---|---|
| **Review item decision completion** | Items with valid decisions / total items requiring decisions in scope. |
| **Remediation confirmation rate** | Mandatory actions verified at targets / total mandatory actions generated. |
| **Overdue review rate** | Items past decision deadline / items currently requiring decisions. |
| **Overdue remediation rate** | Actions past execution deadline / open mandatory actions or total actions per published definition. |
| **Reviewer authority coverage** | Items assigned to authorized reviewers / total items in scope. |
| **Orphan / uncorrelated access** | Accounts/permissions not bound to a valid identity or service owner. |
| **Privilege creep findings** | Permissions no longer fitting after Mover, project end, or expiry. |
| **Direct grant drift** | Permissions granted outside approved roles/policies. |
| **SoD findings** | Unresolved effective-permission or transaction conflicts. |
| **Revocation latency** | Time from revocation decision taking effect until target confirms removal. |
| **Repeated KEEP without evidence** | Decisions retaining sensitive access without justification; quality metric for investigation. |
| **Exception aging** | Exceptions past due or lacking owners/compensating controls. |

### Example Campaign Outcome Reading

Suppose a campaign has **100 review items**. Reviewers decided **95** items: 70 Keep, 20 Revoke, 5 Modify. Thus:

- **Decision completion = 95/100 = 95%**.
- **25** items require changes, corresponding to **20 Revoke + 5 Modify**.
- If only 18 of 25 mandatory actions are confirmed at targets, **remediation confirmation = 18/25 = 72%**.

You cannot claim 95% review completion means 95% of risk is resolved. **5 undecided items** and **7 unconfirmed remediations** remain; open items must be risk-tiered with owners and SLAs.

State denominators clearly to avoid misleading reports: counting by item, entitlement, account, or action yields different numbers. High-risk production access should be analyzed separately rather than buried in aggregate percentages.

## 18. Steps to Design an Access Review Program

A practical rollout roadmap:

1. **Define goals and scope:** curb residual access, privileged access, sensitive data, contractors, non-human identities; align on systems and tenants.
2. **Inventory accounts/permissions:** aggregate identity sources, role catalog, IdP, apps, PAM, cloud, nested groups, and direct grants.
3. **Set risk-based review policies:** scopes, triggers, cadences, reviewers, auto-revocation triggers, and decision deadlines.
4. **Normalize certification data:** grant provenance, owner, account/native ID, scope, expiry, last use if reliable, policy/approval refs.
5. **Resolve reviewer authority:** sources for managers, sponsors, data/app/service owners; independence, delegation, and escalation rules.
6. **Design decision workflows:** Keep, Revoke, Modify, Investigate, Exception; lock decision content to item version.
7. **Connect remediation:** evidenced SCIM/API/PAM/IaC/tickets; idempotent actions and target entitlement readback.
8. **Test end-to-end:** simulate Mover/Leaver, unauthorized reviewers, stale snapshots, orphans, departing service owners, and connector failures.
9. **Pilot on high-risk cohorts:** evaluate item volume, description quality, reviewer effort, and verified remediation rate.
10. **Operate and improve:** monitor drift, unused access, exception rates, reviewer responsiveness, and account scope changes.

### Deliverables to Hand Off to Operations

- **Review scope matrix:** account/entitlement types, systems/tenants, risk tiers, cadences/triggers, reviewers, and owners.
- **Review policy:** Keep/Revoke/Modify criteria, SoD, authority, expiry, escalation, and exceptions.
- **Data contract:** account/identity IDs, grant provenance, permission descriptions, snapshot versions, and observed states.
- **Workflow and SLAs:** decision deadlines, remediation deadlines, states, and retry paths.
- **Evidence contract:** who reviewed, on what basis, what target actions ran, and when verified.
- **Dashboard:** decision completion separated from remediation completion, overdue items, privileged drift, and residual access.

## 19. Common Mistakes

- **Sending only IdP account lists:** skips local accounts, direct cloud permissions, nested groups, and service accounts.
- **Letting reviewers click through without entitlement descriptions:** turns access reviews into rubber-stamping exercises.
- **Routing all permissions to managers:** managers know job needs yet lack authority over tenant data or admin privileges.
- **Allowing beneficiaries to self-certify sensitive access:** creates conflicts of interest and lacks independent authority.
- **Defaulting to `KEEP` on response timeout:** retains anomalous access simply because a reviewer was absent.
- **Confusing reviews with new-access approvals:** reviewers certify existing access; new access still needs proper eligibility/approval/provisioning.
- **Waiting for reviews to revoke Leaver:** increases residual access duration after relationships end.
- **Marking Revoke without executing it:** dashboards show complete while app permissions remain active.
- **Revoking the wrong grant source:** accidentally removes valid access shared across roles or fails to clean up out-of-policy direct grants.
- **Not checking stale snapshots:** a Keep decision re-applies access already revoked by Mover/Leaver.
- **Omitting service account owners:** robots hold production privileges with no one certifying purpose or credentials.
- **Merging decision KPIs with remediation KPIs:** masks high-risk items not yet remediated.
- **Exceptions without expirations or accountable owners:** temporary exceptions gradually become permanent access.

## 20. Practical Exercise: Building an IAM Review Campaign

An enterprise has HRIS for employees, VMS for contractors, an SSO-enabled IdP, a SCIM-enabled expense app, a local ERP system, production cloud, and three CI/CD service accounts. At quarter start, the IAM team must review:

1. Employee A moved from Finance to Engineering yet still holds `FINANCE_ANALYST`.
2. Employee B still holds production cloud admin rights granted for a closed incident.
3. Contractor C's contract expired, yet SaaS still displays the account as `ACTIVE`.
4. Employee D holds `report:read` from both a business role and a project request.
5. Robot E accesses a production bucket; its former service owner left the company.
6. Break-glass account F still exists and has not been checked since the previous drill.

**Requirements:** design a campaign governing both reviewer decisions and actual permission remediation.

1. Build a **review scope matrix** for the six cases, including system/tenant, account type, effective permissions, risk tier, reviewer, and trigger.
2. Indicate which cases **must be revoked immediately under JML/expiry** and which require reviewers to explain business need.
3. Write a JSON review item for account B containing native account ID, cloud scope, grant provenance, `snapshotAt`, reviewer authority, and expiry.
4. Propose rules prohibiting self-certification and handling missing managers, sponsors, or service owners.
5. For Employee D, describe how to revoke one grant source cleanly without breaking valid access from the other source.
6. For Robot E, identify who must confirm, how ownership transfers, credential review, and handling if the workload is inactive.
7. Design `REVOKE` handling for SaaS and local ERP, including status readback and escalation when connectors fail.
8. Propose at least eight test cases, including stale snapshots, wrong tenants, unauthorized reviewers, and unconfirmed `REVOKE`.
9. Given a campaign with 100 items, 95 decisions, and 18/25 confirmed remediations, compute the rates and state what conclusions are not yet permitted.

### Acceptance Criteria

A review design is ready for implementation when:

- Clear **coverage exists across systems, tenants, account types, and entitlements**.
- **Authorized owners/reviewers** exist, with controls for self-certification, delegation, and overdue items.
- Reviewers see **effective permissions, grant provenance, roles/approvals, lifecycle state, scope, and risk**.
- **Mandatory JML/expiry actions** are separated from review decisions needing business judgment.
- Keep/Revoke/Modify/Investigate/Exception outcomes carry rationale and versioned records.
- Every revoke/modify decision has an **action ID, execution status, and target-system permission evidence**.
- Workflows exist for local accounts, direct grants, nested groups, workloads, and privileged access.
- Dashboards separate **review completion** from **remediation confirmation** while surfacing residual access and open exceptions.

**Defining reviews means designing the mechanism that confirms access retains a valid basis across the identity lifecycle.** Reviews deliver value when they uncover inappropriate permissions, obtain decisions from the right owners, and convert decisions into verified changes at target systems. Combined with JML, RBAC/ABAC, IdP, SCIM, and continuous reconciliation, they reduce residual access and produce trustworthy audit evidence.
