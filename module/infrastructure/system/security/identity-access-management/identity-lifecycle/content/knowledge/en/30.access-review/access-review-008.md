# Review Deadlines in Access Review: Managing Due Dates and Controlling Residual Access

An enterprise launches an **Access Review** campaign for managers and system owners to inspect employee access. The deadline is 17:00 on 15/12. By 16/12, the dashboard shows 98% of items approved or rejected, so the campaign is declared “nearly complete.” Yet the remaining 2% includes **Global Administrator** rights, contractors with expired contracts, and an ownerless service account. Meanwhile, among items marked “Revoke,” many remain active in SaaS apps due to connector errors, and some reviewers clicked “Keep” without realizing employees had already transferred departments.

The challenge is not merely **putting a due date on a calendar**. An access review program must define **which actions must complete by when**, **who is accountable when overdue**, **which rights carry residual exposure**, and **what evidence proves decisions were executed**.

A **review deadline** in **Access Review** is the time boundary applied to a campaign, review task, or downstream step to ensure access is **evaluated, decided, and remediated on time**. Deadlines must align with risk level, accountability, identity lifecycle status, and escalation rules. Crucially, **decision deadlines** differ from **revocation deadlines** and **target verification deadlines**.

This lesson belongs to the **Access review** chapter of the **Identity Lifecycle** module in **Identity and Access Management (IAM)**—covering **Joiner–Mover–Leaver (JML)** from proofing and account creation to provisioning, review, and revocation on role shifts. It connects **IdP, SSO, SCIM, RBAC/ABAC, PAM, service accounts, auditing, and reconciliation** to cut **residual access**.

> **Central principle:** “Reviewers clicked complete before the deadline” does not mean “access risk is closed.” Full evidence exists only when retained rights remain valid, removed rights are revoked at enforcement systems, and unverified exceptions are transparently tracked.

## 1. What Is a Review Deadline?

**Access Review** (also called access certification or recertification) is the process where an authorized party **inspects accounts, groups, roles, entitlements, or effective rights** to confirm whether they remain justified by current work, ownership, and policy.

**Review deadlines** govern when each stage must reach its required outcome.

Items under review commonly include:

- Employee application access.
- Directory or IdP group memberships.
- Direct SaaS roles.
- Privileged roles, both **eligible** and **active** in PAM/PIM.
- Cloud, database, and infrastructure admin rights.
- Data access scoped by tenant, project, and resource.
- Contractors, temporary accounts, and obsolete access.
- Service accounts, workload identities, and sensitive credentials.
- Access via delegations, nested groups, or exceptions.
- Ownerless accounts, orphan accounts, or identities unlinked from HR sources.

### 1.1. Why One Dashboard Due Date Is Never Enough

Campaigns span multiple phases:

1. **Collection:** Inventorying data and defining review scope.
2. **Assignment:** Routing to qualified reviewers.
3. **Decision:** Keep, Revoke, Modify, Escalate, or Unable to determine per workflow.
4. **Execution:** Remediating removals or scope reductions.
5. **Verification:** Reading back target system state.
6. **Closure:** Summarizing verified items, exceptions, and open risks.

A single due date typically covers only step (3). Closing the campaign at step (3) hides pending revocations still active in targets.

### 1.2. Review Is Not Login, Provisioning, or Authorization

| Activity | Output | Relationship to Review Deadline |
|---|---|---|
| Authentication/SSO | Verifies user sign-in. | Reviewers must authenticate securely before deciding. |
| Authorization | API/resource ALLOWs or DENYs calls. | Reviews assess whether effective rights remain justified. |
| Manager approval | Confirms business need at grant time. | Does not replace ongoing review of existing access. |
| Access Review | Evaluates keeping, removing, or adjusting access. | Requires deadlines, owners, evidence, and escalation. |
| SCIM/Connector | Syncs supported Users/Groups or entitlements. | Serves as one execution channel post-review. |
| Reconciliation | Compares desired vs. observed state. | Proves remediation completed; flags UNKNOWN if gaps exist. |

A manager approval six months ago does not mean the right remains valid today—especially after **Mover** or **Leaver** events.

## 2. Distinct Deadlines That Must Be Separated

“Review deadline” is easily mistaken for a single timestamp. IAM operations should model at least these distinct milestones:

| Timestamp / Milestone | Meaning | Accountable Party |
|---|---|---|
| **Campaign start** | Collection/task assignment begins. | IAM/IGA campaign owner. |
| **Campaign review deadline** | Overall deadline for reviewer decisions. | Campaign owner and reviewers. |
| **Reviewer task due date** | Deadline for one reviewer or item batch. | Reviewer/manager/resource owner. |
| **Reminder time** | Notice for pending items. | Workflow engine. |
| **Escalation trigger** | Point when overdue tasks route upward. | Workflow owner / escalation owner. |
| **Decision effective time** | When a decision or policy update takes effect per rules. | Policy/IAM engine. |
| **Remediation deadline** | Deadline to execute Revoke/Modify at targets. | Provisioning/target owner. |
| **Verification deadline** | Deadline to verify live target access post-remediation. | IAM reconciliation/target owner. |
| **Exception expiration** | Date a risk exception ceases validity. | Risk acceptor and exception owner. |
| **Grant expiration** | Time an entitlement or JIT grant self-expires. | Entitlement/target policy. |
| **Lifecycle revocation deadline** | Deadline to cut access post-Mover/Leaver per policy. | IAM/target operators. |

**Never conflate these dates.** Even if a reviewer deadline is 15/12, a Revoke decision on `production-admin` made on 10/12 should execute immediately per risk—never waiting until 15/12 just because the campaign window remains open.

### 2.1. Review Cadence vs. Review Deadline

- **Review cadence:** Frequency of campaigns (e.g., quarterly or event-driven).
- **Review window:** Time span open for reviewer decisions.
- **Task due date:** Deadline of a specific task.
- **Remediation SLA:** Maximum time to apply and verify decisions.
- **Next review date:** Target cycle for subsequent review.

Organizations choose intervals by risk and obligations; **no universal cadence or SLA fits all access**.

### 2.2. Review Deadlines Differ from Entitlement Expiry

Example:

```text
Temporary project-reader access:
  entitlementValidUntil = 2026-12-08T17:00:00+07:00

Access review task:
  reviewerDueAt = 2026-12-15T17:00:00+07:00
```

Access expiring on 08/12 must not auto-extend to 15/12 merely because the review task is still open. Likewise, a `KEEP` decision must not extend a grant if policy demands a new request or time-bound re-approval.

## 3. Roles and Responsibilities Around Deadlines

| Role | Deadline Responsibility | Limitation |
|---|---|---|
| **Campaign owner** | Sets scope, launches cycle, tracks progress, closes campaign. | Never silently edits reviewer decisions. |
| **IAM/IGA operations** | Runs workflows, schedulers, data, escalations, remediation. | Never treats automation as human approval. |
| **Line manager** | Confirms employee business need within deadline. | Not the owner of every technical resource. |
| **Application owner** | Evaluates roles and accounts in owned apps. | Needs accurate target data. |
| **Data/resource owner** | Evaluates access to sensitive data/resources. | Does not replace IAM lifecycle authority. |
| **Privileged access owner** | Reviews admin, eligible/active, and exceptions. | Bound by SoD and PAM/PIM policies. |
| **Service/workload owner** | Confirms technical principals stay needed. | Cannot rely on nonexistent HR managers. |
| **Security/risk** | Sets risk gates, handles critical overdue items, exceptions. | Risk acceptance is not remediation. |
| **Provisioning/target owner** | Executes Revoke/Modify on time. | Must supply real readback state. |
| **Audit/compliance** | Inspects evidence and exceptions. | Never issues out-of-authority grants. |

### 3.1. One Entitlement May Need Multiple Reviewers

For `finance-admin`:

- Manager confirms Finance duties.
- Application owner confirms the role is real and required.
- Security or PAM owner verifies SoD/privilege controls.
- Policy dictates whether all or a subset are mandatory.

Deadlines must reflect the **approval/review matrix**: never mark an item decided when only one reviewer responded if policy mandates multiple.

### 3.2. Missing Valid Reviewers Must Be a Finding

If HRIS shows no manager or the manager became a Leaver:

- Never default to `KEEP`.
- Never randomly assign to someone in the same department.
- Place in an **UNASSIGNED / REVIEWER_UNRESOLVED** queue.
- Route to a policy-defined owner/escrow.
- Track deadlines, missing-data reasons, and resolution owners.
- Block departed staff from using stale review links.

## 4. Initializing Deadlines on a Well-Scoped Campaign

### 4.1. Scope Defines the Denominator

Before setting due dates, establish **which inventory is under review**:

- Which systems and tenants.
- Which account types (HUMAN/CONTRACTOR/SERVICE/ADMIN).
- Which direct, inherited, eligible, and active rights.
- Which resources or groups.
- Whether break-glass and local admins are included.
- How expired or ownerless entitlements are handled.
- Which targets lack read APIs or connectors.

If a campaign omits non-IdP access, “100% reviewed” applies **only to the collected set**, never proving 100% of enterprise access was reviewed.

### 4.2. Snapshot vs. Continuous Update

Two data models:

**Snapshot campaign:** Freezes access at `snapshotAt`; reviewers evaluate that static set. Easier to audit, yet requires handling grants appearing or disappearing mid-window.

**Continuous/event-aware campaign:** Updates live as JML/provisioning shifts; requires strict versioning so items do not vanish silently without audit trails or bind old decisions to new grants.

Neither is universally superior; what matters is **disclosing scope, timestamps, and delta-handling rules**.

### 4.3. Checking Completeness Before Assigning Tasks

Campaign metadata should capture:

```text
campaignId
targetSystems / tenantScopes
snapshotAt
populationCount
includedEntitlementTypes
reviewerResolutionStatus
unmappedAccounts
dataFreshness
readErrors / coverageGaps
policyVersion
reviewDeadline
remediationPolicy
```

If a connector reads only 1,000 of 40,000 accounts, never publish full-coverage reporting without flagging **PARTIAL_COLLECTION / UNKNOWN_COVERAGE**.

## 5. Time, Timezones, and Deadline Semantics

Vague deadline definitions falsely flag reviewers overdue or keep privileged access alive past intended cutoff.

### 5.1. Store Absolute Instants for Machine Evaluation

Example:

```yaml
campaignId: review-2026-q4
businessTimeZone: Asia/Ho_Chi_Minh
reviewDueLocal: "2026-12-15 17:00:00"
reviewDueAt: "2026-12-15T10:00:00Z"
```

This is a **conversion example**: 17:00 in Vietnam (+07:00) equals 10:00 UTC. Keep **business timezone** for display while storing an **instant** for consistent scheduler comparisons and audits.

Never store date-only `2026-12-15` and let different servers interpret it as local midnight.

### 5.2. Explicit Inclusive/Exclusive Boundaries

Policy example:

```text
Decision is on time if:
  decisionAcceptedAt <= reviewDueAt

Overdue if:
  trustedClock.now() > reviewDueAt
  AND task lacks a valid decision
```

Organizations may alternatively treat the boundary as exclusive (`< reviewDueAt`). **Define and test boundaries consistently** across APIs and schedulers.

### 5.3. Business Days vs. Calendar Days

When computing `dueAt = assignedAt + 3 days`, specify:

- Three **calendar days** or three **business days**?
- Which weekends and company holidays apply?
- Which calendar applies to reviewers in other tenants/countries?
- If assigned after hours, when does the clock start?
- Does a rerouted task keep its original due date?
- Can clocks pause during outages, and who approves extensions?

These are **business rules**, not naive date math.

### 5.4. Offsets and DST Handling

In regions observing **daylight saving time (DST)**, local `09:00` shifts UTC offset seasonally. Use IANA zones (e.g., `Europe/Paris`) for local business hours rather than hardcoding offsets like `+07:00` globally.

Use **UTC instants** for comparisons; keep business zones for display and calendars. Never rely on browser clocks for server-side enforcement.

### 5.5. Displayed Deadline, Submit Time, and Server Accept Time

A reviewer may click Approve at 16:59:59 while the request reaches the server after 17:00. Define:

- **Decision `acceptedAt`** is the server-confirmed timestamp.
- Queue lag must not rewrite recorded `acceptedAt`.
- Offline/mobile decisions are valid only if policy defines sync protocols and evidence.
- Handle concurrent scheduler/decision updates via transactions or compare-and-set.

Never base timeliness on client clocks or email send times.

## 6. Campaign Timeline Model

### 6.1. Illustrative Milestones

Q4 2026 campaign example:

| Illustrative Time | Activity |
|---|---|
| 01/12 09:00 | Freeze snapshot, verify sources, generate tasks. |
| 02/12 09:00 | Open review for managers and resource owners. |
| 08/12 09:00 | First reminder for pending tasks. |
| 12/12 09:00 | First escalation for unreviewed high-risk access. |
| 15/12 17:00 | Review decision deadline. |
| Post-15/12 | Triage overdue items; execute revokes/exceptions per policy. |
| Per item SLA | Complete remediation and verification. |
| Upon sufficient evidence | Close campaign, documenting open findings clearly. |

Times are illustrative, **not mandatory SLAs**.

### 6.2. Deadline State Flow Diagram

```mermaid
flowchart TD
    A["Create campaign / snapshot + scope"] --> B["Assign tasks to valid reviewers"]
    B --> C["PENDING_REVIEW"]
    C -->|"Valid on-time decision"| D{"KEEP / REVOKE / MODIFY?"}
    C -->|"Approaching due"| E["Reminder"]
    E --> C
    C -->|"Overdue"| F["OVERDUE + escalation"]
    F -->|"Valid reviewer decides"| D
    F -->|"Risk policy requires"| G["Authorized restrict / suspend / exception"]
    D -->|"KEEP"| H["Check policy + lifecycle + evidence"]
    D -->|"REVOKE or MODIFY"| I["Remediation job + separate deadline"]
    I --> J["Read back target access"]
    J -->|"MATCH"| K["VERIFIED"]
    J -->|"MISMATCH / UNKNOWN"| L["Finding + escalation"]
    H -->|"Valid"| K
    H -->|"Invalid"| L
    G --> J
    L --> I
```

This diagram illustrates **possible behaviors**. Not every organization auto-suspends unreviewed access; where used, it must follow risk policy with operational impact safeguards.

## 7. Risk-Based Deadline Design

### 7.1. Do Not Apply One SLA to All Rights

An internal wiki read role carries very different risk than:

- Global/tenant administrators.
- IAM policy managers.
- Secret or key-material readers.
- Bulk personal-data exporters.
- Contractors nearing contract end.
- Non-SSO local admins.
- Production deployment service principals.

Prioritization must weigh **blast radius, provenance, sensitivity, scope, persistence, and observability**.

### 7.2. Illustrative Enterprise-Designed Deadline Matrix

| Access Category | Example Review Window | Overdue Handling | Remediation |
|---|---|---|---|
| Low-sensitivity baseline | 15 business days | Reminder + escalate to manager. | Per risk policy. |
| Sensitive financial/data access | 7 business days | Escalate to data owner/Security. | Data-prioritized. |
| Privileged eligible role | 3 business days | Immediate triage on overdue; consider suspending eligibility. | Revoke/verify per PAM policy. |
| Active privileged session/grant | Follows JIT TTL; never waits for review window. | Expires or revokes per ops policy. | Block at target and verify. |
| Contractor grant nearing expiry | Before contract end date. | Never auto-renew. | Expire/deprovision per contract. |
| Ownerless workload | Upon discovery, triaged by impact. | Assign owner + risk assessment. | Never auto-delete prod workloads blindly. |

**Numbers are educational examples**, not legal mandates or fixed SLAs. Programs must formally approve windows, business calendars, criticality, and exceptions.

### 7.3. Risk-Based Item Prioritization

Queues can prioritize via:

```text
Priority = g(
    privilegeLevel,
    resourceSensitivity,
    accountLifecycleState,
    lastUsed,
    exposureScope,
    credentialRisk,
    reviewerCoverage,
    daysOverdue
)
```

This is a **conceptual function**, not a universal scoring formula. `lastUsed` alone never decides keep/remove: rarely used break-glass accounts may still require protection and drills.

### 7.4. What If a Reviewer Never Responds?

No single rule like “all overdue items auto-KEEP” or “all overdue items immediately DELETE” fits every system.

Sound policies define:

- Which rights **restrict/suspend immediately** lacking attestation.
- Which rights remain briefly to avoid severe outages, backed by formal risk acceptance.
- Who approves exceptions and for how long.
- Next milestone for escalated task resolution.
- Readback steps after restriction or removal.
- Handling critical ownerless resources/service accounts.

Crucially, **Leaver rights due under JML must never be extended simply because a review campaign is still open**.

## 8. Selecting Reviewers and Handling Owner Changes

### 8.1. Qualified Reviewers

- Manager: Confirms employee business need.
- Application owner: Reviews app roles.
- Data owner: Evaluates sensitive data access.
- Privileged role owner: Certifies privileges.
- Service owner: Attests to workload/service principal access.
- Security: Handles exceptions and SoD.

Select reviewers from **authoritative relationship sources**, never user-supplied names/emails.

### 8.2. Manager Transfers or Leaves Mid-Campaign

Example:

```text
01/12: Task assigned to manager A.
10/12: HRIS records Mover; current manager is B.
12/12: A opens old email and clicks KEEP.
15/12: Campaign due.
```

If policy requires current-manager authority, the system must:

1. Detect the manager change.
2. Block A from deciding under stale authority.
3. Reassign or version the task for B.
4. Determine B’s due date per rerouting rules.
5. Audit the reason and owner history.
6. Reject “A clicked before the deadline” once A lost authority.

### 8.3. Delegation and Out-of-Office

Valid delegation requires:

- Verified delegator and delegate identities.
- Permitted review types.
- Scope: tenant, project, risk tier.
- Validity window.
- Anti-self-approval / SoD checks.
- Auditing both acting reviewer and delegator.
- Clear policy on whether the due date stays fixed or adjusts.

Block expired delegates from using old links to certify special privileges.

### 8.4. Workloads Have No HR Line Manager

Machine/service identities need **owning teams, workload sponsors, or platform owners**—never fake employee records pointing to HR managers. Workload deadlines can align with:

- Service catalog review dates.
- Credential rotation/expiration.
- Owner attestation.
- Service decommissioning milestones.
- Periodic verification of API/cloud/secret permissions.

## 9. State Machine: Deadlines, Decisions, and Remediation

### 9.1. Never Collapse All States into COMPLETE

A **review task** can occupy:

| State | Meaning |
|---|---|
| `PENDING` | Awaiting valid decision. |
| `IN_PROGRESS` | Opened or under investigation. |
| `NEEDS_INFORMATION` | Missing context to decide. |
| `REASSIGNMENT_PENDING` | Updating authority/owner. |
| `DECIDED_KEEP` | Authorized reviewer confirmed retention. |
| `DECIDED_REVOKE` | Authorized reviewer requested removal. |
| `DECIDED_MODIFY` | Authorized reviewer requested scope adjustment. |
| `DECIDED_ESCALATE` | Needs alternate routing per policy. |
| `OVERDUE` | Past `dueAt` without valid decision. |
| `INVALIDATED` | Item/decision invalidated by JML/authority change. |

A **remediation** can occupy:

| State | Meaning |
|---|---|
| `PENDING_REMEDIATION` | Removal/update decided, awaiting execution. |
| `IN_PROGRESS` | Connector or owner executing. |
| `APPLIED_UNVERIFIED` | Target ack received, readback pending. |
| `VERIFIED` | Target matches desired state in verified scope. |
| `FAILED` | Explicit failure. |
| `UNKNOWN` | Insufficient evidence due to timeout/ACLs/coverage. |
| `EXCEPTION_ACCEPTED` | Active time-bound risk acceptance; access may persist. |

State names are **learning models**, not mandatory enums across all IGA tools.

### 9.2. Two Critical Clocks

```text
Review task:
  assignedAt -> reviewerDueAt -> decidedAt

Remediation:
  decisionAt -> remediationDueAt -> verifiedAt
```

A `REVOKE` at 15:55 on deadline day meets the **review deadline**, yet if access lingers for days afterward, remediation is **overdue**. Reports must surface both clocks.

### 9.3. Can a Campaign Close While Findings Remain Open?

Programs distinguish two closures:

- **Administrative campaign closure:** Decision collection finished; open items and exceptions handed off with owners.
- **Risk/remediation closure:** All required removals verified, or governed under valid, transparent, time-bound exceptions.

Never report `100% complete` without distinguishing the two; closing with open findings requires a **backlog report**, never erasing traces.

## 10. Reminders, Escalation, and Overdue Handling

### 10.1. Targeted Reminders

Effective reminders state:

- Campaign and task ID.
- Which system the review item covers.
- Exact due date with timezone.
- Item count and risk tier.
- Consequences of going overdue per policy.
- Trusted portal link.
- Support contact if reviewers lack visibility or data.

Never send secrets, sensitive group memberships, or unnecessary HR details over email/chat.

### 10.2. Escalation Enforces Accountability, Never Auto-Approve

An escalation ladder may run:

1. Pre-due: Direct reviewer reminder.
2. Nearing due: Reminder plus campaign owner notice.
3. Past due: Mark **OVERDUE**, notify escalation owner.
4. High risk: Trigger policy-driven access restriction.
5. Prolonged overdue: Log in owned exception/risk register.
6. Invalid reviewer: Reassign by authority.

**Never flip PENDING to KEEP** just to boost completion percentages.

### 10.3. Escalation Must Preserve the Original Deadline

To measure true timeliness, retain:

```json
{
  "taskId": "review-task-2001",
  "originalDueAt": "2026-12-15T10:00:00Z",
  "currentDueAt": "2026-12-17T10:00:00Z",
  "extensionApprovedBy": "risk-owner-02",
  "extensionReasonCode": "APPROVED_EXCEPTION",
  "extensionVersion": 2
}
```

Overwriting `dueAt` from 15/12 to 17/12 erases late history. Track **original deadlines, revisions, and extension approvers**.

### 10.4. Avoiding “Reminder Fatigue”

Minute-by-minute emails train reviewers to ignore alerts. Apply:

- Risk-based cadence and priority.
- Sensible batching within campaigns.
- Suppression once completed or reassigned.
- Deduplication across retries.
- Dedicated escalation channels for urgent privileges.

## 11. Overdue Without Decision: How to Handle Access

### 11.1. Standard Access

If an ACTIVE user holds standard access and the manager is unresponsive, policy must explicitly decide:

- Keep temporarily during an **approved grace period**?
- Escalate to the resource owner?
- Restrict sensitive features?
- Create a time-bound exception?
- Revoke by design lacking valid justification?

**Grace periods are not universal defaults**, particularly for sensitive data or lifecycle anomalies.

### 11.2. Privileged Access

When Global Admin/JIT/PAM review tasks go overdue:

- Trigger high-priority escalation.
- Inspect both eligible and active states.
- Consider temporarily suspending eligible roles per risk policy.
- Never keep active privileged sessions alive just because a campaign stays open.
- Check target sessions/tokens/credentials where supported.
- Track direct grants and nested groups.

Never use review workflows to **extend expired JIT privileges**.

### 11.3. Leaver Accounts or Expired Contractors

Once an authoritative source confirms Leaver or contract expiry, deprovisioning runs per lifecycle policy **without waiting for reviewer replies**.

Example:

```text
User TERMINATED at 10/12 09:00.
Access review task due 15/12 17:00.

Actions:
  - Trigger Leaver deprovisioning immediately when effective.
  - Invalidate stale KEEP tasks if no longer applicable.
  - Read back target/account/session.
  - Record both JML event and campaign finding.
```

### 11.4. Ownerless Service Accounts

Deleting an ownerless production service principal upon overdue review can disrupt critical operations—yet leaving it unchecked indefinitely is also unacceptable.

Follow a structured flow:

1. Triage live purpose/workload.
2. Identify owning team and dependent systems.
3. Inspect granted scopes/credentials.
4. Apply controlled restrictions on high risk.
5. Hand over ownership or plan controlled decommissioning.
6. Read back post-change.
7. Keep finding open until sufficient evidence exists.

## 12. Review Deadlines Across Joiner–Mover–Leaver

Periodic deadlines are one control line; **JML events** drive timely entitlement changes matching live need.

### 12.1. Joiner

For new hires:

- HRIS confirms start date, role, and manager.
- IAM provisions baseline accounts/roles and approved requests.
- Mid-campaign Joiners require clear policy: excluded from snapshot or reviewed as deltas.
- Pre-provisioned rights prior to start date must not be treated as active.
- Never extend start dates or access simply because reviewers haven’t finished.

**Review deadlines do not replace Joiner eligibility checks.**

### 12.2. Mover

Upon department or role change:

- Desired entitlements change.
- Assigned manager/resource owner on review items may change.
- Old rights revoke per lifecycle policy without waiting for campaign end.
- A “Keep Support group” task created pre-Mover may become invalid.
- Decisions require versioning or invalidation on Mover events.
- New rights require current policy/approval.
- Reconciliation verifies old rights lost effective access.

Even tasks completed **before Mover** can lose validity afterward, depending on policy semantics and changed attributes.

### 12.3. Leaver

Upon Leaver:

1. Ingest authoritative event and `effectiveAt`.
2. Block new authn and revoke accounts/entitlements appropriately.
3. Address sessions, tokens, credentials, and privileged roles across targets.
4. Prevent review campaigns from re-granting via prior `KEEP` decisions.
5. Reconcile direct grants, nested groups, and local accounts.
6. Update campaign items to reflect lifecycle state while preserving audit trails.
7. Mark UNKNOWN/exception where target observability is missing.

**Seven days remaining on a review deadline is never a reason to delay Leaver revocation by seven days.**

### 12.4. Rehire

A rehired person may reuse an email while holding a brand-new engagement:

- Link identity via authoritative sources.
- Never auto-restore roles previously KEPT in past campaigns.
- Verify current manager, department, tenant, and job.
- Compute new desired state.
- Open new review items if policy requires certification.

### 12.5. Campaign vs. JML Intersection Matrix

| JML Event | Campaign Item PENDING | Campaign Item Already KEEP | Handling |
|---|---|---|---|
| Joiner | New account may sit outside snapshot. | Not applicable prior. | Delta review or coverage note. |
| Mover | Manager/scope may now be wrong. | KEEP may be stale. | Reassign/revalidate; revoke old access. |
| Leaver | Never wait for decision. | KEEP cannot override Leaver. | Deprovision and readback. |
| Contractor expiry | Sponsor/conditions changed. | KEEP never extends contract. | Revoke per contract end. |
| Emergency privilege revoke | Review still open. | KEEP cannot restore privilege. | Block per security event. |
| Workload decommission | Service owner confirms. | Historical KEEP loses basis. | Revoke machine privileges and secrets. |

## 13. Review Deadlines with IdP, SSO, and SCIM

### 13.1. IdP/SSO Is Not Authority for Every Permission

IdP authenticates reviewers and displays groups. However:

- SaaS apps hold direct roles.
- SP sessions cache claims.
- Issued access tokens remain usable until expiry.
- Local accounts bypass SSO.
- Cloud admin roles come from separate policies/trusts.
- API keys/secrets have independent lifecycles.

Thus, a campaign reading only IdP groups **does not prove total effective access inside target apps**.

### 13.2. SCIM After a Revoke Decision

Flow:

```text
Reviewer -> REVOKE role
  -> IAM updates desired state
  -> SCIM/connector PATCHes User/Group (if supported)
  -> Target responds accepted/success
  -> IAM reads back role and account
  -> Check session/API authorization where needed
  -> VERIFIED or MISMATCH/UNKNOWN
```

SCIM does not automatically revoke local roles, OAuth tokens, or open sessions. Never treat HTTP success alone as proof of **remediation deadline met**.

### 13.3. Reviewer SSO

Reviewers should decide only after:

- Authenticating via SAML/OIDC or policy-compliant assurance.
- Mapping to a stable identity ID and tenant.
- Passing authorization for that exact task/scope.
- Confirming they are not a Leaver or stripped of reviewer rights.
- Completing step-up auth if privileged review policy requires.
- Recording server timestamps and task revisions.

An email link confers zero authority if the clicker lacks permission.

### 13.4. RBAC/ABAC Within Review Scope

**RBAC** supplies roles and groups. **ABAC** enforces attributes like department, project, tenant, owner, classification, lifecycle state, and environment.

A manager may KEEP `report-reader`, yet ABAC still blocks cross-tenant or over-classified documents. Reviews require **role scope** and **effective access**, not just role names.

## 14. Privileged Access and JIT Under Review Deadlines

### 14.1. Eligible and Active Need Different Handling

Someone may hold:

- Eligible Global Admin activation rights.
- A 30-minute active elevation.
- Standing direct grants outside PAM.
- Sessions/tokens from prior activations.

Campaigns must clarify coverage so reviewers don’t see “not currently active” and overlook **eligible privilege** ready for activation later.

### 14.2. Never Let Review Deadlines Extend JIT

Example:

```text
JIT activation expiresAt = 2026-12-12T10:00:00Z
Privileged access review dueAt = 2026-12-15T10:00:00Z
```

Activation must end at the JIT TTL. An incomplete campaign never extends it to 15/12. If the target permits access past activation expiry, that is a **remediation/security finding** separate from the review task.

### 14.3. Triaging Overdue Privileged Access

Questions for high-risk triage:

1. Does the principal/account have an owner?
2. Is it ACTIVE, eligible, or both?
3. Are approvals current and properly scoped?
4. Are there direct roles/bypasses outside PAM?
5. Are revocation and readback supported?
6. Are break-glass dependencies impacted?
7. Will suspension impair recovery?
8. Who accepts risk if immediate resolution fails?

Blindly hitting `REVOKE_ALL` without analysis risks outages, especially on emergency and service identities.

## 15. Review Deadlines for Service Accounts and Workloads

### 15.1. Service Principals Need Appropriate Reviewers

Machine identities carry:

| Attribute | Review Question |
|---|---|
| Workload ID | Which job/service uses this principal? |
| Owner team | Which team is accountable? |
| Environment | Production/staging/dev? |
| Purpose | Why does the principal need access? |
| Effective entitlements | Any excessive out-of-scope rights? |
| Credential | Password, API key, certificate, or federated token? |
| Last verified use | Evidence the workload is active? |
| Planned decommission | Scheduled retirement date? |
| Target systems | Where to revoke/rotate if scope changes? |

Machine accounts lack HRIS line managers; routing to the “creator’s manager” breaks once the creator leaves.

### 15.2. When a Service Owner Is Unresponsive

- Escalate to the service catalog owner or platform owner.
- Assess workload criticality.
- Distinguish **orphaned ownership** from **orphaned accounts**.
- Check whether credentials were exposed to Leavers.
- Narrow scopes or rotate credentials by risk.
- Plan decommissioning and rollback for unneeded resources.
- Never default to KEEP merely to avoid disruption.

### 15.3. Credential Expiry Differs from Review Deadlines

An API key expiring 10/12 must rotate/revoke on schedule even if the service account review closes 15/12. Conversely, a far-future key expiry does not prove the team still needs it.

## 16. On-Time Decisions vs. On-Time Remediation

### 16.1. Three Outcomes to Separate

An item can achieve:

1. **Reviewed on time:** Valid reviewer decision before `dueAt`.
2. **Remediated on time:** Revoke/Modify executed at target before deadline.
3. **Verified on time:** Target state confirmed before verification deadline.

Example:

```text
Review due:       15/12 17:00
Reviewer REVOKE:  15/12 16:00     -> reviewed on time
Connector sent:   15/12 16:05
Target removed:   16/12 11:00
Readback verified:16/12 11:20
Remediation due:  15/12 20:00     -> remediation overdue
```

On-time review percentages can look high while risk closure lags.

### 16.2. Properties of a KEEP Decision

KEEP requires:

- Authorized reviewer.
- Specific entitlement/scope, not a vague label.
- Eligible identity (ACTIVE, valid contract).
- No SoD/risk policy violations.
- Valid job/resource/owner context.
- Decision timestamp, policy version, and evidence.

A KEEP issued prior to a Leaver loses validity after the Leaver event. Never treat campaign decisions as **revocation-immune grants**.

### 16.3. Properties of REVOKE/MODIFY Decisions

Specify:

- Exact rights removed and which app/tenant/project.
- Direct and indirect grant paths.
- Execution start timing.
- Risk-based remediation/verification SLA.
- Verified target state.
- Alternate session/token paths to check.
- Accountable owner on failure.

**“Revoke requested” ≠ “Revoke applied” ≠ “Revoke verified.”**

## 17. Workflow Architecture for Deadline Orchestration

### 17.1. Typical Components

- **IGA/IAM campaign service:** Scope, owners, campaign lifecycle.
- **Inventory/reconciliation service:** Entitlements and actual state.
- **Identity source/HRIS:** Managers, employment status, JML events.
- **Reviewer task service:** Assignments, decisions, revisions.
- **Deadline scheduler:** Due/overdue detection, reminders, escalations.
- **Policy engine:** Risk tiers, reviewer matrices, expiries, transitions.
- **Notification service:** Email/chat/portal alerts.
- **Provisioning connector:** SCIM/API/direct target adapters.
- **Target readback:** Verifies effective rights where supported.
- **Audit/evidence store:** Logs decisions, timestamps, policy versions, exceptions.

### 17.2. Interaction Diagram

```mermaid
sequenceDiagram
    participant IAM as IAM/IGA Campaign
    participant HR as HRIS/Identity Source
    participant S as Deadline Scheduler
    participant R as Reviewer
    participant P as Policy/Workflow
    participant T as Target/SCIM Connector
    participant A as Audit/Reconciliation

    IAM->>HR: Resolve current identity, manager, owner
    HR-->>IAM: Relationship + lifecycle version
    IAM->>P: Create review tasks with dueAt
    P->>S: Register deadline & reminders
    S->>R: Notify review task
    R->>P: KEEP / REVOKE / MODIFY
    P->>HR: Revalidate authority and lifecycle
    HR-->>P: Authoritative status
    P->>A: Record decision + policy version
    alt Revoke or Modify
        P->>T: Apply desired entitlement change
        T-->>P: Operation response
        P->>T: Read back account/role/session where supported
        T-->>P: Actual observed state
        P->>A: Verified result or finding
    else Keep
        P->>A: Evidence of valid decision/scope
    end
    S->>P: Periodic overdue detection
    P->>A: Escalation/exception evidence
```

Ensure the scheduler **never manufactures KEEP decisions**. Schedulers orchestrate timing; authorization and policy govern state transitions.

### 17.3. Deadline Engines Must Not Create Grant Loops

An `OVERDUE` event triggers escalation; a `REVOKE` spawns remediation. Messages can arrive late or duplicate. Every handler needs **idempotency and state guards** to avoid accidentally granting access, widening scopes, or deleting valid rights.

## 18. Data Models for Campaigns, Tasks, and Remediation

### 18.1. Illustrative Campaign JSON

```json
{
  "campaignId": "access-review-2026-q4",
  "scope": {
    "tenantIds": ["tenant-a"],
    "systems": ["finance-saas", "corp-directory", "cloud-prod"],
    "identityTypes": ["HUMAN", "CONTRACTOR", "WORKLOAD"]
  },
  "snapshotAt": "2026-12-01T02:00:00Z",
  "startsAt": "2026-12-02T02:00:00Z",
  "reviewDueAt": "2026-12-15T10:00:00Z",
  "businessTimeZone": "Asia/Ho_Chi_Minh",
  "policyId": "quarterly-access-certification",
  "policyVersion": "v6",
  "campaignOwner": "iam-governance",
  "scopeComplete": false
}
```

Fictional example; `scopeComplete=false` flags missing collection proof, not a standardized status enum.

### 18.2. Illustrative Review Item JSON

```json
{
  "taskId": "review-task-2001",
  "campaignId": "access-review-2026-q4",
  "subjectId": "person-1045",
  "subjectType": "HUMAN",
  "targetSystem": "finance-saas",
  "targetAccountId": "user-target-81",
  "entitlementId": "finance-exporter",
  "resourceScope": "tenant-a/project-42",
  "privilegeRiskTier": "HIGH",
  "reviewerId": "person-0090",
  "reviewerAuthoritySource": "hris",
  "reviewerAuthorityVersion": 71,
  "assignmentRevision": 2,
  "originalDueAt": "2026-12-15T10:00:00Z",
  "currentDueAt": "2026-12-15T10:00:00Z",
  "status": "PENDING",
  "decision": null
}
```

IDs and risk tiers are illustrative. Real systems require strict enums, schemas, ACLs, and explicit null/unknown handling.

### 18.3. Decision and Remediation Event

```json
{
  "decisionId": "decision-2601",
  "taskId": "review-task-2001",
  "assignmentRevision": 2,
  "actingReviewerId": "person-0090",
  "decision": "REVOKE",
  "acceptedAt": "2026-12-15T09:30:00Z",
  "policyVersion": "v6",
  "remediation": {
    "operationId": "revoke-7781",
    "targetSystem": "finance-saas",
    "dueAt": "2026-12-15T13:30:00Z",
    "state": "APPLIED_UNVERIFIED",
    "verifiedAt": null
  }
}
```

Not a SCIM or vendor-specific schema. **Decision IDs, operation IDs, and timestamps** separate “chose Revoke” from “target removed.”

## 19. Deadline Scheduling: Algorithms and Correctness

### 19.1. Policy-Driven Due Date Calculation

Pseudocode example:

```text
calculateReviewDueAt(task, policy, calendar):
    base = max(task.assignedAt, policy.campaignStartsAt)
    limit = policy.campaignReviewDueAt

    if policy.riskTier(task) == HIGH:
        riskDue = addBusinessHours(
            base, policy.highRiskReviewHours, calendar
        )
    else:
        riskDue = addBusinessDays(
            base, policy.standardReviewDays, calendar
        )

    return min(riskDue, limit)
```

This illustrates **one design option**, not a universal rule. Define rules when tasks are assigned **after `campaignDueAt`** or reassigned: raise a finding, grant an authorized extension, or move to a follow-up campaign.

### 19.2. Schedulers Emit Events Without Altering Decision Semantics

```text
for task in tasksWithDueAtBefore(now):
    if task.hasValidFinalDecision:
        continue

    if task.status in [CANCELLED, INVALIDATED]:
        continue

    publishIdempotentOverdueEvent(
        task.id,
        task.assignmentRevision,
        task.currentDueAt
    )

    applyRiskBasedEscalationPolicy(task)
```

If task state changes mid-scan, handlers must **re-read live state**. A late OVERDUE event must never turn a valid KEEP/REVOKE decision back to pending.

### 19.3. Idempotency Key

Keys can combine:

```text
(eventType, taskId, assignmentRevision, dueAt)
```

Keys prevent duplicate alerts/escalations across retries. Ensure **key semantics match business changes**: valid deadline extensions create new versions without overwriting past deadlines.

### 19.4. Boundary Race Conditions

Two concurrent actors:

- Reviewer submits a decision.
- Scheduler marks the task OVERDUE.

Require consistent transactions:

1. Server records `acceptedAt` and `decisionRevision`.
2. Compare against `dueAt` on the same task version.
3. Permit only valid state transitions.
4. Overdue handlers re-read decisions before escalating.
5. Audits distinguish `decisionAcceptedAfterDeadline` from rejected/invalid decisions.

Do not rely solely on an hourly cron job for exact boundary enforcement.

## 20. Illustrative SQL/Java for Overdue Calculation

### 20.1. Querying Undecided Tasks

Conceptual SQL:

```sql
SELECT task_id, reviewer_id, current_due_at, risk_tier
FROM review_tasks
WHERE status IN ('PENDING', 'IN_PROGRESS', 'NEEDS_INFORMATION')
  AND current_due_at < :trustedNowUtc
  AND campaign_id = :campaignId;
```

Never mutate states or fire emails directly from a raw SELECT. Schedulers must verify authorization, revisions, escalation rules, and idempotency.

### 20.2. Java Types for Deadlines

```java
import java.time.Instant;
import java.time.ZoneId;

record ReviewDeadline(
    Instant originalDueAt,
    Instant currentDueAt,
    ZoneId businessZone,
    long revision
) {}

enum ReviewTaskState {
    PENDING,
    IN_PROGRESS,
    DECIDED_KEEP,
    DECIDED_REVOKE,
    DECIDED_MODIFY,
    OVERDUE,
    INVALIDATED
}

boolean isOverdue(
    Instant now,
    ReviewDeadline deadline,
    boolean hasValidDecision
) {
    return !hasValidDecision
        && now.isAfter(deadline.currentDueAt());
}
```

This snippet uses **`Instant`** to avoid timezone bugs. `isAfter` expresses **overdue strictly past `dueAt`**; production code must also enforce state, policy boundaries, trusted clock sources, and grace rules.

### 20.3. Using an Injectable Clock for Testing

Rather than scattering real-time system calls, inject `Clock` via dependency injection; unit tests use a fixed clock to verify:

- One tick before deadline.
- Exactly at deadline.
- One tick past deadline.
- Changing display timezones.
- Versioned extensions.
- Concurrent decision vs. scheduler races.

No sleeping or mutating production system clocks is needed.

## 21. Remediation SLAs and Target Readback

### 21.1. When Does the Remediation Clock Start?

Depending on policy, `remediationDueAt` starts from:

- When REVOKE is accepted.
- When the JML event takes effect.
- When a risk finding is discovered.
- An earlier policy/regulatory cutoff.

Never **assume** remediation clocks wait until campaign closure; Leavers demand much faster cutoff.

### 21.2. Evidence Classification

| Outcome | Evidence | Can Remediation Close? |
|---|---|---|
| `REQUESTED` | IAM queued revoke job. | Not yet. |
| `ACKNOWLEDGED` | Connector/target accepted request. | Insufficient. |
| `APPLIED` | Target confirmed mutation. | Readback needed per policy. |
| `VERIFIED` | Target access matches desired state; timestamped. | Yes, within verified scope. |
| `MISMATCH` | Target still holds invalid role/access. | No; remediate. |
| `UNKNOWN` | Query/ACL error or missing data. | Never auto-close. |

### 21.3. Access Paths Outside Connectors

Removing a group may fail to remove:

- Direct roles in SaaS apps.
- Nested groups in another directory.
- Local admin accounts.
- Established SSO sessions.
- Live API/refresh tokens.
- Personal SSH keys/credentials.
- Eligible privileged roles in PAM/PIM.
- Cloud role trusts or privileged service principals.

Readback therefore requires multiple sources. **Disclose evidence scope** rather than using one group readback to claim all paths are clean.

### 21.4. Revocation Must Never Resurrect Stale Grants

A campaign might deliver a late KEEP after a Leaver already stripped access. Reconciliation must never treat **historical decisions** as immutable desired state once an identity is TERMINATED.

Always check authoritative sources, lifecycle versions, and live policies before any **GRANT** or **RESTORE**.

## 22. Deadline Extensions and Exception Acceptance

### 22.1. Extending Deadlines Is Not a Routine UI Action

For risky reviews, extending a due date requires:

- Concrete justification.
- Authorized extension approver.
- Affected risk tier/entitlements.
- New deadline and cap on repeated extensions.
- Compensating controls (monitoring, scope limits).
- Preserved original/current deadline trace.
- Resolution plan for open tasks/remediation.

Overdue reviewers must never edit their own `dueAt` to appear “on time.”

### 22.2. Review Extension vs. Risk Acceptance

**Deadline extension** grants “more time to decide or execute.” **Risk acceptance** means “an authorized risk owner accepts a specific bounded risk for a finite period.” They are not equivalent.

Risk acceptances require:

- Specific finding/subject/entitlement/resource.
- Risk severity and rationale.
- Independent, SoD-compliant risk owner.
- Compensating controls.
- Exception expiration.
- Monitoring conditions and re-review date.
- Approval and escalation evidence.
- Rules barring exceptions past Leaver/contract expiry where prohibited.

### 22.3. Access Does Not Auto-Extend During Review Extensions

If a grant’s `expiresAt` is 10/12, extending review to 18/12 **does not extend the grant**. Access and review systems need explicit alignment when expirations diverge.

## 23. Data Quality and False Deadline Reporting Risks

### 23.1. Missing Accounts or Roles in Campaigns

When inventory omits live access:

- Completion rates use an artificially small denominator.
- Privileged accounts skip reviewer routing.
- Campaigns appear on-time while orphaned access thrives.
- Movers miss legacy nested groups needing removal.

Measure **coverage** independently from **review completion**.

### 23.2. Insufficient Context for Reviewers

A task saying “Role X — Keep/Revoke” leaves managers blind to:

- What Role X actually is.
- Which apps/resources use it.
- Which privileges on which tenants it confers.
- Who owns/granted it.
- Reliable recent usage.
- Alternate accounts of the same person.
- Direct grants, nested memberships, and linked service identities.

When context is missing, provide **NEEDS_INFORMATION / ESCALATE** rather than forcing KEEP to hit metrics.

### 23.3. Last-Used Alone Does Not Justify Deletion

Unused break-glass accounts remain vital; heavily used access can still reflect abuse. **Last-used is a signal**, evaluated alongside duties, policies, owners, resources, and risk.

### 23.4. Decisions Have Temporal Scope

A review on a 01/12 snapshot may hold then, yet the user transfers on 10/12. Bind decisions to exact **grant IDs and scopes**. If a group is deleted and recreated with the same name as a new grant instance, prior decisions must not carry over automatically.

## 24. Deadline Audit Trails

### 24.1. Key Events Requiring Audit Logs

- Campaign created/opened/closed.
- Snapshot completed/partial.
- Task assigned/reassigned.
- Due date created/extended.
- Reminders sent/delivered (where tracked).
- Escalations triggered/acknowledged.
- Reviewer decisions submitted/accepted/rejected as stale.
- Grants marked KEEP/REVOKE/MODIFY.
- Remediation jobs started/applied/failed.
- Target readbacks verified/mismatch/unknown.
- Exceptions approved/expired/revoked.
- JML events invalidating tasks/decisions.

### 24.2. Audit Event Example

```json
{
  "eventType": "ACCESS_REVIEW_OVERDUE",
  "eventId": "review-event-9007",
  "campaignId": "access-review-2026-q4",
  "taskId": "review-task-2001",
  "taskRevision": 2,
  "originalDueAt": "2026-12-15T10:00:00Z",
  "currentDueAt": "2026-12-15T10:00:00Z",
  "observedAt": "2026-12-15T10:00:04Z",
  "reviewerRef": "person-0090",
  "riskTier": "HIGH",
  "taskState": "PENDING",
  "escalationPolicyId": "privileged-review-v6",
  "result": "ESCALATION_CREATED",
  "correlationId": "review-corr-0021"
}
```

IDs and policies are fictional. Logs must exclude passwords, raw access tokens, private keys, or unneeded HR files.

### 24.3. Preserving Evidence Integrity

- Server-derived timestamps with synchronized clocks.
- Decisions bound to verified reviewer identities.
- Versioned, authorized deadline edits.
- Logs protected from unauthorized reviewer tampering.
- Correlation IDs linking task → decision → remediation → readback.
- Data minimization preserving outcome explainability.
- Defined retention, ACLs, and audit export support.

### 24.4. Evidence-Based Finding Closure

Never close `REVOKE_OVERDUE` simply because an owner typed “done.” Require **proof access ceased** at targets or an active approved exception, disclosing unobservable paths.

## 25. Meaningful KPIs and Reporting

### 25.1. Never Rely on One Completion Metric

| KPI | Meaning | Interpretation Risk |
|---|---|---|
| **Review decision completion** | Valid decisions / total in-scope items. | Does not measure applied revocations. |
| **On-time decision rate** | On-time decisions / items due in window. | Requires explicit denominator and timezone. |
| **Overdue review items** | Items past `dueAt` lacking valid decisions. | Break down by risk tier. |
| **Reviewer coverage** | Items with verified reviewers / total items. | Assigned unauthorized reviewers remain flawed. |
| **Campaign inventory coverage** | Collected access / estimated in-scope access. | Denominator uncertain if targets lack APIs. |
| **Remediation completion** | REVOKE/MODIFY acknowledged by targets. | ACK does not equal VERIFIED. |
| **Verification rate** | Remediations passing readback / total needing verification. | Never count UNKNOWN as success. |
| **Overdue high-risk findings** | Sensitive rights missing SLA. | One item outweighs many routine ones. |
| **Post-Leaver access-block latency** | Time from Leaver effective to target DENY. | Specify which access paths were tested. |
| **Deadline extension rate** | Share of extended tasks and reasons. | Extensions hide workflow issues if `originalDueAt` is lost. |
| **Reassignment/stale-reviewer rate** | Tasks reassigned due to owner changes. | Signals lagging manager data. |
| **Exception aging** | Age of active exceptions. | Risk acceptance never replaces remediation. |

### 25.2. Defining Denominators

Example:

```text
decisionCompletionRate =
  validDecisions / reviewItemsInDeclaredScope

onTimeDecisionRate =
  validDecisionsAcceptedByDueAt / itemsDueInPeriod

verifiedRemediationRate =
  verifiedRevokeOrModify / revokeOrModifyItemsNeedingVerification
```

These are **suggested definitions**. Explicitly govern invalidated, newly discovered, duplicated, partial-collection, and exception items. Never silently drop high-risk items from denominators.

### 25.3. What Dashboards Should Display

- Total items by scope and risk.
- Pending, decided, overdue, invalidated.
- On-time vs. overdue by reviewer/team/target.
- Original vs. current deadlines.
- Revoke/Modify pending, failed, verified, unknown.
- Highlighted privileged access and Leaver findings.
- Systems with incomplete data.
- Expired/expiring exceptions.
- Backlog drivers: missing managers, missing owners, failing connectors, slow reviewers.
- Actual elapsed time from decision to target verification.

Never substitute reminder counts for review results.

## 26. Testing Deadlines and Edge Cases

### 26.1. Test Matrix

| ID | Scenario | Expected |
|---|---|---|
| `DDL-01` | Decision arrives before `dueAt`. | On-time per policy. |
| `DDL-02` | Decision arrives at exact `dueAt`. | Handled per published boundary rule. |
| `DDL-03` | Decision arrives after `dueAt`. | Marked late/overdue without altering timestamps. |
| `DDL-04` | Reviewer in a different timezone. | Evaluated against identical UTC instant. |
| `DDL-05` | Business-day calculation hits weekend/holiday. | Follows configured calendar. |
| `DDL-06` | Task decided yet late reminder event arrives. | No wrong alert or decision overwrite. |
| `DDL-07` | Scheduler emits duplicate overdue event. | Idempotent; no duplicate escalation. |
| `DDL-08` | Reviewer A leaves; manager B replaces. | Reassigned; A’s decisions blocked. |
| `DDL-09` | Delegation expires before Approve/KEEP. | Action DENIED. |
| `DDL-10` | Reviewer attempts to edit own deadline. | Rejected without authority. |
| `DDL-11` | Approved deadline extension. | Stores original/current `dueAt` and audits. |
| `DDL-12` | Overdue task under non-auto-revoke policy. | Escalated per policy; never auto-KEEP. |
| `DDL-13` | Overdue privileged eligibility. | Triaged/suspended if policy requires. |
| `DDL-14` | Leaver precedes review `dueAt`. | Deprovisioned without waiting for review. |
| `DDL-15` | Mover transfers departments mid-campaign. | Old access invalidated/revoked per policy. |
| `DDL-16` | Stale KEEP arrives post-Leaver. | Does not re-grant access. |
| `DDL-17` | On-time Revoke fails at connector. | Decision on-time; remediation FAIL/UNKNOWN. |
| `DDL-18` | Connector succeeds yet role lingers at target. | Verification FAILS; not FULFILLED. |
| `DDL-19` | SaaS account disabled yet API token active. | Do not declare all access clean. |
| `DDL-20` | Ownerless service account. | Finding created, triaged; never deleted blindly. |
| `DDL-21` | Review window passes while JIT TTL still active. | Governed by both review risk policy and JIT TTL. |
| `DDL-22` | JIT TTL expires before review due. | JIT terminates on TTL; never waits for campaign. |
| `DDL-23` | Inventory pagination cuts off at page 1. | Coverage never marked COMPLETE. |
| `DDL-24` | Out-of-IdP direct grant absent from review. | Coverage gap and reconciliation finding. |
| `DDL-25` | Decision lacks reviewer authority evidence. | Not counted as valid review. |
| `DDL-26` | Campaign closes with UNKNOWN remediations. | Open risks and owners disclosed, never hidden. |
| `DDL-27` | Old review event arrives after newly created same-named grant. | Never mis-applied to new grant instance. |
| `DDL-28` | Reviewer KEEPs out-of-scope cross-tenant access. | Scope expansion blocked per policy. |
| `DDL-29` | Policy version shifts mid-campaign. | Versions recorded and transitions handled properly. |
| `DDL-30` | System/client clock modified. | Server-side trusted time governs. |

### 26.2. Concurrency and Race Tests

Verify:

- Near-simultaneous decision submission and overdue event.
- Task reassignment racing with old manager’s Keep click.
- Leaver event racing with retrying provisioning job.
- Revoke decision racing with separate grant request.
- Campaign closing while connector reports APPLIED prior to readback.
- Extension approved after task already crossed overdue.

The goal is not ensuring **late events never happen**, but ensuring **stale events never mutate current state against policy**.

### 26.3. Test Without Polluting Production Data

Use sandboxes, synthetic principals, and approved test tenants. Never test revocations on live production users, lock real admins, or mint privileged tokens out of scope just to measure deadlines.

## 27. Case Study: Q4 Access Review Campaign

### 27.1. Context

An organization operates:

- **HRIS:** Authoritative source for staff, managers, and contract end dates.
- **IAM/IGA:** Launches campaigns and routes reviewers.
- **IdP/SSO:** Accounts and groups.
- **SCIM connector:** Syncs Users/Groups to supported SaaS.
- **PAM/PIM:** Eligible/active privileged roles.
- **Cloud/SaaS:** Some direct grants and local accounts.
- **Reconciliation:** Compares desired vs. actual state.

The campaign covers **1,000 review items** due 15/12/2026 at 17:00 (+07:00). Numbers are illustrative.

### 27.2. Four Special Items

| Item | State on 12/12 | Risk |
|---|---|---|
| A: ACTIVE employee’s `finance-reader` | Manager KEPT; scope fits. | Lower if evidence complete. |
| B: `global-admin eligible` | Unreviewed by privileged owner. | High; potential admin elevation. |
| C: `contractor-app-admin` | Contractor contract expired 10/12. | Must not wait for campaign to revoke. |
| D: `svc-payroll-export` | Owner departed; workload may still run. | Requires owner/credential verification. |

### 27.3. Actions Before the Deadline

**Item A:** KEEP is valid when manager holds authority, subject is ACTIVE, scope fits, and no policy conflicts exist. Audit captures `acceptedAt`.

**Item B:** Escalate immediately to privileged owner; check both eligible and active roles. If overdue, apply dedicated risk policy—never auto-KEEP or permit infinite activation.

**Item C:** Deprovision on contract expiry **effective 10/12**, never waiting for 15/12; read back SaaS and tokens/sessions where possible.

**Item D:** Triage workload, transfer team ownership, inspect direct grants/secrets; retain valid workloads with controls and a risk owner rather than deleting blindly.

### 27.4. On 15/12

Suppose:

```text
Items in scope:                    1,000
Valid review decisions:              980
  KEEP:                              740
  REVOKE / MODIFY:                   240
Lacking valid decision:               20

Among 240 REVOKE/MODIFY decisions:
  Target verified:                   210
  Target mismatch:                    20
  Unknown due to API/readback error:  10
```

**Decision completion = 980/1,000 = 98%.** Yet **verified remediation = 210/240 = 87.5%** across items requiring verification in this illustrative calculation. You cannot declare all risks closed from the 98% headline.

Classify the **20 pending** items by risk, and assign owners, SLAs, and fixes for the **20 mismatches** and **10 unknowns**.

### 27.5. After the Deadline

- Lock overdue status by trusted timestamps.
- Escalate unreviewed items, especially privileged ones.
- Execute remediation against separate deadlines.
- Read back targets and open findings for lingering roles.
- Block stale KEEP approvals from re-granting after JML shifts.
- Close campaign reporting with transparent unclosed counts.
- Remediate inventory blind spots before next cycle.

### 27.6. Case Study Lesson

**Strong deadline governance tracks progress across every control layer**, not just button clicks. Secure programs isolate **Leavers**, **privileges**, **service accounts**, and **target verification** as distinct risks rather than burying them inside average completion rates.

## 28. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Single `dueDate` across all phases. | Conflates review and revocation. | Separate review/remediation/verification deadlines. |
| Dropping timezones or instants. | Mis-evaluates lateness across zones. | UTC instant + business zone. |
| Overwriting original deadline on extension. | Erases overdue audit history. | Retain `originalDueAt` and revision history. |
| Leaving missing/Leaver reviewers unresolved. | Stalled tasks or stale-authority decisions. | Authority resolution + reassignment. |
| Auto-approving all overdue items. | Excess privilege persists. | Risk-based escalation; no implicit KEEP. |
| Auto-deleting all overdue service accounts. | Production outages. | Owner triage and planned decommissioning. |
| Waiting for review deadlines to revoke Leavers. | Prolonged residual exposure. | Independent event-driven JML revocation. |
| Treating KEEP as permanent. | Ignores Movers, Leavers, and expiries. | Live-state policy + periodic/event review. |
| Measuring completion only on assigned items. | Misses direct grants and orphan accounts. | Measure coverage + reconciliation. |
| Merging eligible and active privileged roles. | Misses privilege activation paths. | Review eligible, active, and sessions. |
| Reading only IdP groups. | SaaS local roles/tokens survive. | Target-specific readback. |
| Treating SCIM success as verified revocation. | Data-plane access persists. | Verify actual/effective access. |
| Duplicate reminders on retries. | Reviewer fatigue and noisy escalations. | Idempotency and state guards. |
| Ignoring decision revisions. | Old decisions apply to new grants. | Bind tasks/grants by version. |
| Conflating UNKNOWN with MATCH. | Masks unverified exposure as clean. | Coverage gaps/exceptions. |
| Hiding scope/risk from reviewers. | Bad KEEPs from missing context. | Full entitlement catalogs and context. |
| Logging raw tokens/secrets in audits. | Credential leaks. | Minimal evidence + redaction. |
| Deleting pending items at campaign close. | Loses backlog and risk visibility. | Separate administrative vs. risk closure. |
| Rolling back policies by restoring old entitlements. | Re-grants Leaver access. | Separate policy rollback from live lifecycle desired state. |
| Optimizing solely for % completion. | Incentivizes rubber-stamping. | Track high-risk overdue, remediation, and quality. |

## 29. Exercises and Case Questions

### Scenario A — On-Time Decision, Slow Revoke

A reviewer picks REVOKE at 16:00 on deadline day. The connector removes the role 3 days later, yet the dashboard reads “review completed on time.”

**Question:** What is missing from the report?

**Hint:** Separate decision compliance from remediation and verification SLAs. Track from decision until target genuinely denies access.

### Scenario B — Former Manager Decides on Final Day

A user transfers departments before the deadline; the task went to the former manager, who clicks KEEP post-Mover.

**Question:** Why is an on-time timestamp insufficient?

**Hint:** Reviewer authority and desired entitlements changed. Revalidate, invalidate/reassign, and handle old rights via JML.

### Scenario C — Unresponsive Past Deadline

An eligible privileged role lacks a decision. Policy avoids auto-revoking all standard rights, yet privileged access mandates dedicated escalation.

**Question:** How should we proceed?

**Hint:** Risk-based triage via privileged owner/Security, inspect JIT eligible/active, suspend/restrict if policy directs, and read back. Never auto-KEEP.

### Scenario D — Unsubstantiated Deadline Extension

A manager edits `dueAt` from 15/12 to 25/12 in the UI so the dashboard clears overdue flags, with no approver or reason.

**Question:** What must change in the design?

**Hint:** Dedicated extension roles, risk-based approvals, `originalDueAt`/`currentDueAt`, revisions, audits, and honest on-time metrics preserving late history.

### Scenario E — Service Account Owner Resigned

A payroll-sync bot holds admin API rights while its human custodian became a Leaver. Review goes overdue and the system wants to delete the bot.

**Question:** What are the risks of immediate deletion versus leaving it forever?

**Hint:** Assess workload, owning team, credential exposure, least privilege, rotation, and decommission plans. Log a dated/owned finding.

### Scenario F — Residual Token

A reviewer REVOKED the IdP group and SCIM succeeded. An old API token still exports data.

**Question:** What states are review and remediation in?

**Hint:** Decision and provisioning may be applied, yet effective access is unverified; address tokens/resource policies per capability.

### Scenario G — 100% Campaign Missing Accounts

A SaaS app holds 800 accounts; the connector reads 500; all 500 are reviewed before the deadline.

**Question:** Can we report 100% of SaaS access was reviewed?

**Hint:** No. Report 100% of the 500 collected items alongside the coverage gap and uninspected slice.

### Scenario H — Two Events Arrive Together

The scheduler generates OVERDUE at 17:00:01; the reviewer submitted KEEP accepted at 16:59:59, yet the event ran before DB replication caught up.

**Question:** How do we avoid false escalations?

**Hint:** Check live source state/version and `acceptedAt`, use idempotent handlers and strong consistency, and reconcile false escalations caused by replication lag.

## 30. Review Deadline Implementation Checklist

1. Are **review cadence, review window, `reviewer dueAt`, `remediationDueAt`, and `verificationDueAt`** separated?
2. Does the campaign specify scope/tenants/targets and disclose inventory completeness?
3. Are `snapshotAt`, policy versions, and post-snapshot delta rules recorded?
4. Does each item include subject, entitlement, scope, risk tier, and true grant provenance?
5. Are reviewers verified via trusted manager/resource/workload ownership?
6. Are Mover/Leaver reviewers or expired delegates blocked from deciding?
7. Is SoD-violating self-certification blocked for sensitive rights?
8. Are deadlines stored as **absolute instants** alongside business timezones?
9. Are inclusive/exclusive `dueAt` boundaries clearly specified?
10. Do business-day/calendar-day and holiday calculations follow explicit policies?
11. Can task `dueAt` vary from campaign `dueAt` by risk tier?
12. Are tasks assigned post-campaign-deadline governed properly?
13. Are reminders risk-appropriate without infinite duplicates?
14. Do escalations carry owners/authority without auto-KEEPing on overdue?
15. Do extensions require approval and preserve `originalDueAt`/revisions/audits?
16. Are extensions separated from time-bound **risk acceptances**?
17. Does the state machine separate **decision** from **remediation** and **verification**?
18. Do `MISMATCH`/`UNKNOWN` states exist when targets cannot verify access?
19. Are KEEP decisions bound to specific grant instances/scopes and lifecycle states?
20. Do REVOKE/MODIFY items execute on independent SLAs without waiting for campaign close?
21. Is **time to last effective access blocked** tracked post-revoke where policy requires?
22. Are Leavers revoked upon effective lifecycle events without waiting for reviewers?
23. Do Movers revalidate or invalidate stale manager/entitlement decisions?
24. Are stale/duplicate events blocked from re-granting access post-Leaver?
25. Do Joiners/rehires compute fresh desired entitlements rather than inheriting old KEEPs?
26. Does IdP/SSO authenticate reviewers while target apps enforce resource authorization?
27. Is SCIM success distinguished from verified role/session/token revocation?
28. Do RBAC/ABAC checks cover nested groups, direct grants, scopes, tenants, and sensitivity?
29. Do privileged reviews cover **eligible and active**, standing grants, PAM/JIT, and break-glass?
30. Do service accounts/workloads have dedicated owners and lifecycles rather than fake HR managers?
31. Are non-connector/non-SSO paths and coverage gaps explicitly identified?
32. Do schedulers and callbacks enforce **idempotency, version guards, and race handling**?
33. Are decision timestamps, escalations, and `dueAt` extensions logged intact?
34. Are passwords, raw tokens, session cookies, private keys, and excess data excluded from logs?
35. Do dashboards separate **decision completion, on-time review, verified remediation, and unknown**?
36. Are high-risk overdue items broken out rather than buried in total task counts?
37. Does campaign closure hand off unresolved findings with owners and SLAs?
38. Are boundary/timezone/business-calendar and manager-reassignment cases tested?
39. Are mid-campaign JML events and post-decision connector retries tested?
40. Can the program prove **retained access is justified and removed access is actually blocked**?

## Conclusion

**Review deadlines** are far more than a single Access Review end date. They are a set of **timestamps carrying distinct semantics, owners, and risk tiers**—spanning task assignment and reviewer decisions through **remediation and verification**. Sound deadline management demands explicit scope, authorized reviewers, consistent time handling, controlled reminders/escalations, approved exceptions, and audits proving what truly completed.

Within the **Identity Lifecycle**, periodic deadlines must work alongside **Joiner–Mover–Leaver**, never replacing event-driven provisioning/revocation obligations. **IdP/SSO** handles authentication and supported groups; **SCIM/connectors** push account/entitlement updates; **RBAC/ABAC/PAM** govern privileges and risk; and **target readback and reconciliation** prove live effect. Only when organizations separate **“reviewed on time”** from **“revoked and verified on time,”** expose UNKNOWNs honestly, and prioritize high-risk paths does Access Review meaningfully curb **residual access**.
