# Measuring Completion Rates in Access Recertification

> **Chapter:** Access recertification
>
> **Lesson:** Measuring completion rates
>
> **Module:** SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE
>
> **Context:** Identity lifecycle management in IAM following the **Joiner–Mover–Leaver (JML)** model, connecting HRIS, IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing to reduce residual access.

## 1. Why Measure Completion Rates?

An enterprise launches an **Access Recertification** campaign to review 120 entitlements. At period end, the system shows 100 entitlements received reviewer decisions. The dashboard displays “83.3% complete.”

That number may be **accurate yet insufficient**. If 26 decisions called for revoking or adjusting access yet only 19 were executed and verified at the target systems, the fact that reviewers clicked buttons does not mean the risk was resolved.

**Completion rate measurement** in Access Recertification is the design and calculation of metrics showing **how many review objects have reached each required stage**, relative to the in-scope population, at a defined measurement timestamp.

At least three questions must be separated:

1. **Review completion:** For how many entitlements have authorized reviewers made decisions?
2. **Timeliness:** How many decisions were made before the deadline?
3. **End-to-end closure:** How many entitlements have been decided, acted upon, and verified accurate per the decision—including target revocation or adjustment?

You must also assess **coverage**, priority for high-risk privileges, and cases that cannot yet be verified.

### 1.1. Short Example

| Campaign Outcome | Count |
|---|---:|
| In-scope entitlements required for review | 120 |
| Entitlements with valid decisions | 100 |
| Valid decisions before deadline | 90 |
| KEEP/RETAIN decisions | 74 |
| REVOKE decisions | 16 |
| MODIFY decisions | 10 |
| REVOKE/MODIFY verified executed | 19 |

Assuming the 74 retention decisions hold valid approvals and require no target changes:

- **Decision completion rate:** 100 / 120 = **83.33%**.
- **On-time decision rate across total scope:** 90 / 120 = **75%**.
- **Post-decision remediation rate:** 19 / (16 + 10) = **73.08%**.
- **End-to-end verified closure rate:** (74 + 19) / 120 = **77.5%**, provided the 74 KEEPs passed required verification checks.

These illustrative numbers share **the exact same snapshot and counting rules**, rather than representing any real organization's figures.

## 2. What Is Access Recertification?

**Access Recertification** is the periodic or event-driven activity confirming that **currently existing entitlements remain necessary, bound to the right subject, properly scoped, and policy-compliant**.

A campaign may ask managers, application owners, data owners, or role owners to decide on:

- RBAC roles, group memberships, and direct entitlements.
- Access across SaaS apps, cloud IAM, repositories, or databases.
- Resource scopes, tenants, projects, regions, and data classifications.
- Privileged accounts and service principals.
- Access for contractors, guests, and external partners.
- Leftover access after Mover/Leaver or contract expiration.
- Exceptions and time-bound temporary grants.

### 2.1. “Reviewed” Does Not Necessarily Mean “Remediated”

If an entitlement is marked **REVOKE**, the reviewer finished the **decision**, yet the target system may still permit access. That is the gap between finishing governance clicks and achieving the security objective.

### 2.2. Ultimate Goal

Access recertification must uncover **unjustified access**, overly broad rights, SoD conflicts, orphan accounts, and residual access. Completion rates are an operational signal; they do not automatically prove all remaining access is right.

## 3. Unit of Counting: What Is a Review Item?

For trustworthy ratios, define **what each “1” in the numerator/denominator represents**.

A **review item** can be:

- A **subject–entitlement** pair at an app/tenant.
- A grant on a specific resource instance.
- A role assignment in a cloud project.
- A direct ACL granted on a document.
- A service principal holding a role on an API/resource.
- A controlled grouping of entitlements.

**Never equate by default:** employee count, reviewer count, access requests, accounts, and entitlements. One person may have 15 privileges to inspect; one reviewer decision might affect multiple rights if the tool supports group reviews.

### 3.1. Review Item Identifying Key

Example logical key:

~~~text
campaignId
snapshotId
reviewItemId
principalId / principalType
targetSystemId
tenantId
entitlementId
resourceScopeId
grantSource
~~~

A dedicated ID can replace a long composite key; semantic fields help verify **no double counting** when the same privilege appears through multiple sources.

### 3.2. One Privilege via Multiple Grant Paths

A subject may read documents via group A and direct ACL B. Reviewing only group A still leaves read access through B. Depending on campaign goals, define:

- **Assignment-level review:** inspects each grant source individually.
- **Effective-access review:** inspects actual capability to access the resource.
- **Role/group ownership review:** inspects role design/ownership.

Never add different unit types into one ratio without normalizing and publishing counting rules.

### 3.3. Reviewer Task vs. Review Item

A reviewer receives one task holding 20 entitlements. Clicking “complete task” after handling only 18 items is something the system must catch. **Task completion rate** and **item decision completion rate** must be separated.

## 4. Designing the Review Item Lifecycle States

An illustrative state model:

~~~mermaid
stateDiagram-v2
    [*] --> IN_SCOPE
    IN_SCOPE --> ASSIGNED: Assign reviewer
    ASSIGNED --> IN_REVIEW: Under evaluation
    IN_REVIEW --> DECIDED_KEEP: Retain access
    IN_REVIEW --> DECIDED_REVOKE: Revoke
    IN_REVIEW --> DECIDED_MODIFY: Adjust
    IN_REVIEW --> ESCALATED: Missing basis or conflict
    DECIDED_KEEP --> VERIFIED_CLOSED: Eligibility checks pass
    DECIDED_REVOKE --> REMEDIATING: Dispatch target removal
    DECIDED_MODIFY --> REMEDIATING: Adjust scope/privileges
    REMEDIATING --> VERIFYING: Readback
    VERIFYING --> VERIFIED_CLOSED: Matches desired state
    VERIFYING --> PARTIAL: Access remains or verification error
    PARTIAL --> REMEDIATING: Remediate
    ESCALATED --> IN_REVIEW: Valid decision obtained
    VERIFIED_CLOSED --> [*]
~~~

State names are **learning examples**, not an IAM product API standard. Each workflow must explicitly declare which states count toward:

- **Decision completed**.
- **Remediation required**.
- **Remediation verified**.
- **End-to-end closed**.
- **Blocked/escalated**.

### 4.1. Never Let Auto-Close Mask Missing Decisions

If after the deadline the system automatically marks all requests APPROVED/KEEP without an authorized person's confirmation, do not call that “100% reviewer completion.” Separate **governed rule-based auto-decisions** from **actual reviewer decisions** and log provenance clearly.

### 4.2. “Not Applicable” Needs Evidence

A review item may be marked `NOT_APPLICABLE` if a grant was validly deleted or the initial snapshot erred. Never silently drop it from the denominator; require reason, owner, timestamp, and scope-adjustment policy.

## 5. Denominator: Total Scope Requiring Completion

Simple formula:

~~~text
Completion rate (%) = Numerator / Denominator * 100
~~~

The **denominator** must be **the count of in-scope review units defined by explicit rules**, not “whatever items happen to show on screen today.”

A campaign may choose:

- **Frozen cohort:** captures the access snapshot at start date and keeps that item set as the historical denominator.
- **Rolling cohort:** updates as new rights/users/targets appear, with defined cutoff dates and cohorts.
- **Hybrid:** retains the baseline cohort for committed reporting while tracking late-arriving grants in a supplemental cohort.

### 5.1. Why Is a Frozen Denominator Needed?

If a campaign launches with 120 items, hides/deletes 20 overdue items from the queue, and displays 100/100 = 100%, that is **shrinking the denominator to inflate percentages**.

A safe approach:

- Lock the initial cohort with a snapshot ID.
- Explicitly log invalid/cancelled/excluded cases **without erasing trails**.
- Track baseline and adjusted denominators side by side if adjustments are permitted.
- Report post-snapshot added items in a separate cohort.

### 5.2. Entitlement Disappears Before Reviewer Evaluation

If SCIM/Leaver removed a grant after the snapshot:

- Do not simply delete the item from the dashboard.
- Record a resolution such as `PREEMPTIVE_REVOKE` per policy.
- Verify the grant truly vanished at the target.
- Declare which metrics count that item and whether reviewer confirmation is needed.

Without evidence, “permission disappeared from feed” is insufficient to mark review complete.

### 5.3. Genuinely Invalid Items

For instance, a duplicate entitlement record caused by an import bug. Policy may permit removing it from the adjusted denominator once verified. Reporting should display:

~~~text
Original snapshot items = 120
Verified duplicate exclusions = 2
Approved adjusted denominator = 118
Open exclusions needing validation = 1 (still counted in interim scope)
~~~

Never flip a pending exclusion to excluded merely because someone picked a reason in the UI.

## 6. Metric 1: Decision Completion Rate

**Decision Completion Rate** measures the share of in-scope review items that received a **policy-valid decision**, regardless of whether target enforcement finished.

~~~text
Decision Completion Rate (%) =
    Validly Decided Review Items
    / In-Scope Review Items
    * 100
~~~

Example:

~~~text
In-scope = 120
Valid decisions = 100

Decision Completion Rate = 100 / 120 * 100 = 83.33%
~~~

### 6.1. What Makes a Decision Valid?

It may require:

1. Reviewer holds authority on the item at decision time.
2. Decision belongs to supported final types: KEEP, REVOKE, MODIFY, or other clearly defined outcomes.
3. Scope and beneficiary are resolved.
4. SoD satisfied: reviewer does not self-certify sensitive rights where policy forbids it.
5. Timestamp, policy version, and required justification exist.
6. Decision is not cancelled/superseded without resolution.

Clicking “Save draft” or opening an item to view must not count as a valid decision.

### 6.2. Reviewer-Based vs. Item-Based Metrics

Three reviewers own 100, 10, and 10 items respectively. Two reviewers finish completely while the reviewer owning 100 items finishes none:

- Reviewer task-completion rate: 2/3 = 66.67%.
- Item completion rate: 20/120 = 16.67%.

Both can be useful, yet unit differences must be stated explicitly.

### 6.3. Reviewer Response Metrics

You can track response rate separately: items touched by reviewers or tasks opened. Response is not equivalent to a valid decision; never use “seen/opened” as completion.

## 7. Metric 2: On-Time Decision Completion Rate

**On-time** measures **timeliness of decisions**, not just total decisions collected.

Two common denominators mean different things:

~~~text
On-time vs scope (%) =
    Valid decisions made by dueAt
    / In-scope review items
    * 100

On-time among decided (%) =
    Valid decisions made by dueAt
    / All valid decisions made
    * 100
~~~

With 120 items, 100 valid decisions, and 90 on time:

- On-time vs. scope = 90/120 = **75%**.
- On-time among decided = 90/100 = **90%**.

**Do not show only 90%** if 20 items remain undecided, because that hides unreviewed backlog.

### 7.1. Campaign-Wide vs. Item-Specific Deadlines

A campaign may have month-end `dueAt`, while sensitive items enforce shorter item deadlines. Measure on-time against the **deadline applicable to that specific item**, not an arbitrary timestamp.

### 7.2. Deadline Extensions

If a campaign extends, preserve `originalDueAt` and `currentDueAt`, change approval, and report against original deadlines where required. Never back-shift `dueAt` forward and claim all decisions were always on time.

### 7.3. Do Not Equate Late-Completed with Uncompleted

An item completed late can raise decision completion yet **must not count as on-time** against the initial deadline unless policy explicitly defines valid extensions.

## 8. Metric 3: Remediation Completion Rate

Items decided REVOKE or MODIFY normally require applying target changes.

~~~text
Remediation Completion Rate (%) =
    Remediation-required Items Verified at Target
    / All Remediation-required Items
    * 100
~~~

Example:

~~~text
REVOKE = 16
MODIFY = 10
Total needing remediation = 26

Verified remediation = 19
Remediation Completion = 19 / 26 * 100 = 73.08%
~~~

### 8.1. Do Not Count “Command Dispatched Successfully” as Remediated

A SCIM PATCH returning 200 while a local role remains active must not count as verified. Read back effective grants or run controlled behavioral tests.

### 8.2. MODIFY Can Involve Multiple Changes

A MODIFY decision downgrading `global-admin` to `project-viewer` completes only once **the broad old privilege is revoked** and **the narrow new scoped privilege** is verified. Granting `viewer` while `global-admin` remains is `PARTIAL`.

### 8.3. Do Not Divide by the Whole Campaign for Remediation

If the denominator is 120 yet only 26 items needed changes, dividing 19/120 obscures execution effectiveness on assigned work. This metric's denominator must be **items requiring remediation**.

### 8.4. When Zero Remediation Is Needed

When no items require remediation, the denominator is 0. Report **Not Applicable (N/A)** rather than mechanically showing 100%—for instance, “0/0 — no remediation required.”

## 9. Metric 4: End-to-End Verified Closure Rate

This metric reflects **entitlements that completed the entire recertification loop**, not just reviewer decisions.

An item is **verified closed** when:

- If KEEP: decision is valid and mandatory checks (if any) passed; existing access complies with policy.
- If REVOKE: access slated for removal is evidenced inactive at target.
- If MODIFY: old access removed/adjusted properly and target access verified.
- If another disposition: satisfies its corresponding closure flow rather than mere status flip.

~~~text
End-to-End Verified Closure Rate (%) =
    Verified Closed In-Scope Review Items
    / In-Scope Review Items
    * 100
~~~

From our opening example, assuming the 74 KEEPs satisfied required checks and 19 of 26 modifications verified:

~~~text
Verified closed = 74 + 19 = 93
Denominator = 120

End-to-end closure = 93 / 120 * 100 = 77.50%
~~~

### 9.1. Why Different from Decision Completion?

- 100 items have decisions.
- 93 items completed end-to-end lifecycle.
- 7 items are decided yet awaiting remediation/verification.
- 20 items lack valid decisions.

That provides concrete actionable insight beyond “83.3% completed.”

### 9.2. KEEP Still Has Conditions

Do not count every KEEP as verified merely from a button click. Sensitive privileges may require reviewer authority, SoD, owner, data classification, and identity/grant status checks.

## 10. Never Add or Mix Ratios With Different Units

Several metrics get mistakenly merged:

| Name | Numerator | Denominator |
|---|---|---|
| Decision completion | Items with valid decisions | In-scope review items |
| On-time completion vs. scope | Items decided on time | In-scope review items |
| Reviewer task completion | Completed reviewer tasks | Assigned reviewer tasks |
| Remediation completion | Remediation-required items verified | Remediation-required items |
| End-to-end closure | Fully closed-loop items | In-scope review items |
| Coverage | Access assignments brought into control scope | Reviewable assignments in inventory |
| Exception resolution | Properly resolved/approved exceptions | Exceptions requiring handling |
| High-risk closure | High-risk items verified closed | In-scope high-risk items |

Never take an arithmetic average of these ratios and label it “overall completion” without a clear composite model; they measure **distinct stages or populations**.

### 10.1. Completion Is Not Correctness

A reviewer can keep every entitlement before the deadline—achieving 100% decision completion—while failing to catch overly broad rights. Completion measures **process progress**, not decision quality.

### 10.2. Recertification Does Not Replace Continuous IAM

Periodic access reviews cannot substitute for immediate revocation upon Leaver, incident, lost device, or contract end. High completion does not prove JML revocation latency meets SLA.

## 11. Stratifying by Risk and Privileged Access

A 95% campaign-wide rate can mislead if the remaining 5% contains **all production-admin, payment-approver, or sensitive-data entitlements**.

Therefore report in parallel:

- Completion for **high-risk** and **critical-risk** items.
- Completion across privileged roles and service accounts.
- Completion by target system, tenant, business unit, and data classification.
- Count of undecided critical items and unverified remediations.
- Age of overdue items; which items pose the highest risk.

### 11.1. High-Risk Decision Completion

~~~text
High-Risk Decision Completion (%) =
    High-Risk Items with Valid Decisions
    / All High-Risk In-Scope Items
    * 100
~~~

Example with 30 high-risk items, 24 validly decided:

~~~text
24 / 30 * 100 = 80%
~~~

### 11.2. High-Risk End-to-End Closure

Suppose out of 24 high-risk decisions, 18 are valid KEEPs and 6 need remediation, with 4 of 6 verified:

~~~text
High-risk verified closed = 18 + 4 = 22
High-risk closure = 22 / 30 = 73.33%
~~~

That 73.33% high-risk closure matters more than 90% campaign-wide decisions. Teams must apply identical state rules and denominators.

### 11.3. Risk-Weighted Rates

As a secondary indicator, organizations may define **risk-weighted completion**:

~~~text
Weighted Completion (%) =
    SUM(weight(item) * completedIndicator(item))
    / SUM(weight(item))
    * 100
~~~

Where the indicator is 1 when an item reaches a **specific state** (such as verified closed), and 0 otherwise.

Example organization-governed weights:

| Risk Tier | Illustrative Weight |
|---|---:|
| Critical | 8 |
| High | 4 |
| Medium | 2 |
| Low | 1 |

**This is not an IAM standard weight set.** Weights must have an owner, version, risk basis, and never change silently mid-campaign. Always display raw rates and pending counts alongside.

### 11.4. Never Let Weighted Rates Mask Absolute Counts

A 97% weighted completion might still hide two unrevoked `production-admin` credentials. Dashboards must surface **absolute counts and lists of critical exceptions** alongside ratios.

## 12. Coverage: Did Enough Access Enter the Review?

A campaign reaching 100% completion across 50 entitlements when real inventory holds 500 still leaves most of the access surface unreviewed.

**Review Coverage Rate** is an independent KPI:

~~~text
Coverage (%) =
    Distinct Reviewable Grants Represented in Campaign
    / All Eligible Reviewable Grants in Defined Inventory
    * 100
~~~

If defined inventory holds 500 in-scope assignments and the campaign includes only 450 valid assignments:

~~~text
Coverage = 450 / 500 * 100 = 90%
~~~

When all 450 items are reviewed, campaign decision completion = 100%, yet **coverage is only 90%**. Never conclude “all corporate access was reviewed.”

### 12.1. Inventory and Blind Spots

Access sources may include:

- IdP groups, nested groups, SaaS role mappings.
- Target SCIM Users/Groups.
- Local accounts and direct roles outside IdP.
- Cloud IAM bindings, resource policies, database grants.
- Directly granted ACLs, share links, delegated rights.
- Guest, contractor, service principal, and workload accounts.
- Privileged accounts and break-glass entitlements.
- Legacy access lacking owners or connectors.

No single SCIM feed proves complete inventory if applications hold local permissions or standalone API keys.

### 12.2. Account vs. Entitlement Coverage

An account holding no reviewable entitlements may not generate entitlement review items yet still belongs in account inventory. Coverage must clarify whether it means **entitlement coverage**, **account coverage**, or **system coverage**.

### 12.3. Inherited Privileges

If access comes via parent groups or folders, state whether the campaign reviews grant sources or effective access. Never double-count the same privilege, nor skip a grant path merely because access was seen via another path.

## 13. Reviewer Assignment and Completion Accountability

No decision is valid if the decision maker lacks authority or fails to understand the resource.

Typical roles:

| Reviewer | Strength | Watch Out For |
|---|---|---|
| Manager | Knows employee job needs | May not know detailed app roles |
| Application owner | Knows application functions | Does not always know individual job need |
| Data owner | Knows data sensitivity and scope | May not know all group mappings |
| Role owner | Understands roles and inherited rights | Must cross-check business justification |
| Privileged access owner | Knows admin risks | Needs SoD and extra evidence |
| Workload owner | Knows job/production dependencies | May have switched teams or become Leaver |

### 13.1. Unassigned Reviewers Are Not Out-of-Denominator

If an entitlement lacks an owner so nobody knows whom to assign, that is a governance issue. Keep the item as **`UNASSIGNED` or `BLOCKED_OWNER_MISSING`** rather than dropping it from the denominator to boost completion.

### 13.2. Reviewer Delegation

When a reviewer is on leave, workflows may designate a substitute under authorized, time-bound rules. Store original reviewer, delegate, reason, and timestamp. Delegation never grants the delegate the actual entitlements they review.

### 13.3. SoD on Self-Reviewing Own Access

Where policy prohibits admin self-certification, a KEEP decision submitted by the role holder themselves must not count as valid. Route to an independent reviewer; preserve change history without silent overwrites.

### 13.4. Escalation When Overdue

Each task needs `dueAt`, owner, escalation tiers, and reassignment paths. Reporting can show:

- Which reviewers still have backlogs.
- Which high-risk items are nearing due.
- Which decisions lack justification.
- Which remediations exceed SLA.
- Which blockers stem from missing reviewers, unreachable targets, or bad data.

Never substitute reminder spam for review quality.

## 14. How Joiner–Mover–Leaver Affects Denominators and Completion

JML creates mid-campaign changes. Define clear rules for items shifting after the snapshot.

### 14.1. Joiner

New hires joining mid-campaign:

- Under a **frozen cohort**, new grants usually go to a **new-grant delta** or next cycle per policy.
- Under a **rolling cohort**, new items may enter the denominator with join timestamps.
- New grants require proper approval/provisioning; never replace initial provisioning with recertification.
- Do not mix not-yet-effective rights into active-assignment denominators if metrics count active access only.

### 14.2. Mover

Employees changing department, role, branch, or tenant mid-cycle:

1. IAM processes Mover at the authoritative effective timestamp without waiting for campaign end.
2. Old grants may be revoked before the reviewer decides.
3. Snapshot items need transparent resolution: reviewer decision, policy auto-revocation, or verification needed.
4. For new privileges, define whether they belong in the current cohort or delta.
5. Prevent old Mover events from reactivating revoked rights.

### 14.3. Leaver

A user departing mid-campaign:

- The Leaver workflow must immediately handle accounts, groups, roles, and sessions/tokens per policy.
- Do not silently erase the departed user's review items from reports.
- Items may be marked **`verified revoked by lifecycle`** if policy allows and target evidence suffices; never turn them into reviewer KEEP.
- While revocation is incomplete, status stays PARTIAL/PENDING—never “resolved” solely because HRIS states TERMINATED.

### 14.4. JML Cutoffs Do Not Wait for Recertification

Access review is a periodic check control. Leaver/Mover events demand their own SLA response; hitting 100% recertification does not prove JML handling was timely.

## 15. Reconciling IdP, SSO, SCIM, and Effective Access

Typical architecture:

~~~mermaid
flowchart TD
    HR[HRIS / JML Source] --> IAM[IAM / IGA Review Campaign]
    IDP[IdP: Identity and Groups] --> IAM
    IAM --> REVIEW[Reviewer Decisions]
    REVIEW --> QUEUE[Remediation Queue]
    QUEUE --> SCIM[SCIM / Target APIs]
    SCIM --> SAAS[SaaS Roles and Membership]
    IAM --> AUDIT[Audit / Metrics Store]
    SAAS --> VERIFY[Target Readback / Effective Access]
    VERIFY --> AUDIT
    IDP --> SSO[SSO / Authorization Server]
    SSO --> API[Resource API / Enforcement]
    API --> VERIFY
    AUDIT --> DASH[Completion Dashboard]
~~~

### 15.1. IdP Group ≠ Actual SaaS Access

Sometimes a user is removed from an IdP group yet still retains:

- Directly granted local roles.
- Other groups granting the same role.
- Existing sessions/cookies or issued tokens.
- API keys or delegated access.
- Direct resource ACLs.

When a review decides REVOKE, define verified closure criteria **around the grant path and actions/resources to block**.

### 15.2. SSO Does Not Replace Recertification Decisions

Successful SSO login proves only authentication conditions per contract. A user may still lack resource authorization once a reviewer requests revocation.

### 15.3. SCIM Success ≠ Closure

SCIM can update Users/Groups, yet does not by default revoke local grants, browser sessions, or tokens. HTTP success is **operation** evidence; true completion requires appropriate target verification.

### 15.4. RBAC and ABAC in Reviews

- **RBAC:** reviewers see roles and groups yet need to know which actions roles grant.
- **ABAC:** decisions also depend on subject/resource/context attributes like department, region, classification, and ownership.
- **Recertification:** must check whether roles/grants stay appropriate and decision inputs are fresh.

An unchanged role where a subject switched regions may still require restricting effective access.

## 16. Service Accounts, Workloads, and Guests in Metrics

Never count only employee accounts and claim the campaign finished for **all identities**.

### 16.1. Service Principals and Workload Identities

A non-human identity may use:

- Cloud IAM roles/bindings.
- Client credentials and workload federation.
- mTLS certificates or API keys.
- Secrets granting database/API access.
- CI/CD runners or batch service accounts.

When measuring completion, each principal/grant needs an **accountable review owner**, runtime dependencies, and lifecycle status.

### 16.2. Owner Leaves or Switches Teams

If a service principal's owner became a Leaver, do not default the item to “N/A.” **Assign a new owner or decide principal deprovisioning**, and handle unjustified grants.

### 16.3. Credential TTL Differs from Entitlement Lifetime

A 5-minute workload token can still be minted indefinitely if the service principal retains a long-lived role. Reviews must check **grants and trust bindings**, not just token lifetimes.

### 16.4. Guests/Contractors

Guests may receive access via invitations, groups, or direct sharing. Separate:

- Contract/partnership end date.
- Guest account term.
- Resource grant expiration.
- External IdP and session state.

An expired invitation does not prove access of a guest who accepted earlier also expired.

### 16.5. Metrics Broken Down by Identity Type

Dashboards should cover employee, contractor, guest, privileged, and service/workload cohorts. 100% completion in one group does not offset orphan-admin grants in another.

## 17. Data Quality: How to Measure When States Are Uncertain?

Sources can diverge:

- IAM shows REVOKED yet target remains ACTIVE.
- Reviewer decided yet approval lacked authority.
- Snapshot contains duplicate entitlements.
- Subject ID collided due to email mapping.
- Nested groups failed to expand accurately.
- SaaS readback API timed out.
- Policy/access catalog omitted resource owner.
- Leaver event arrived late or out of order.

### 17.1. Unknown Must Never Count as Success

If a target fails to return data, keep the item as **`UNKNOWN` / `PENDING_VERIFICATION`**. Never mark VERIFIED just because an errored response showed no privilege.

### 17.2. Missing Reviewer Metadata

Items lacking reviewer owners stay in the denominator or go through an audited scope-adjustment workflow. They are **exceptions to resolve**, never excuses for dashboards to silently shrink totals.

### 17.3. Cached Evidence Can Be Stale

Reading a fresh IAM cache does not prove the SaaS target just updated. Readback must record **source, `observedAt`, `sourceVersion`**, and verification method, especially for sensitive resources.

### 17.4. Never Use Email as an Immutable Identity Key

Emails change or get recycled. Use immutable subject IDs and target resource IDs to avoid attributing one person's decisions to another.

## 18. Snapshots, Cohorts, and Cross-Period Comparability

A campaign should publish:

- Campaign ID, review cycle, owner, and target systems.
- `snapshotAt`, scope rules, inventory source version.
- Original cohort size and adjusted cohort size.
- Post-snapshot item addition/removal rules.
- `dueAt`, grace/extension rules, and timezone.
- Definitions of states and outcome categories.
- Metric specification version.
- Data freshness and dashboard `as-of` timestamp.

### 18.1. Frozen vs. Rolling Cohorts Report Differently

Example:

~~~text
Day 1: 120 items
Mid-cycle: 10 new grants, 5 grants revoked per Leaver

Frozen cohort:
  keeps the original 120 items with resolutions for the 5 Leaver items

Rolling cohort:
  may grow to 130 items if the 10 new grants enter scope
  without simply subtracting the 5 revoked items from the denominator
~~~

Both can be valid if clearly defined and published. Never compare two campaigns unconditionally when cohort/counting rules differ.

### 18.2. Adjusted Denominators Need History

If removing duplicates or out-of-scope items after verification:

- Preserve the original snapshot and exclusion event.
- Confirm rationale by authority.
- Record adjusted denominator.
- Keep item audit trails intact.
- Never treat an unapproved exclusion request as already excluded.

### 18.3. Dashboard Snapshot vs. Inventory Snapshot

A dashboard at 10:00 may show recent decisions against an inventory captured at month-start. Display both **decision-state `as-of` timestamp** and **denominator `snapshotAt`** to prevent misreading “latest data.”

## 19. Residual Access and Remediation Verification

**Remediation** executes modification or revocation decisions; **verified remediation** has evidence the target reached the required state.

For a REVOKE decision:

1. Dispatch revocation request for the right principal/tenant/entitlement.
2. Receive operation response.
3. Read back actual grant/role/ACL at target.
4. Where needed, run valid, controlled negative access tests.
5. Inspect sessions/tokens or alternate grant paths per policy.
6. Mark `VERIFIED_CLOSED` when met, otherwise keep `PARTIAL`.
7. Retry/escalate without losing audit trails.

### 19.1. MODIFY Needs Two-Sided Checks

Narrowing from tenant-wide to one project:

- Is old broad access gone?
- Is new narrow access provisioned?
- Do any alternate paths retain broad access?
- Did edits introduce unintended out-of-scope impacts?

Count remediation complete only when expected state holds.

### 19.2. Leaver Residual Access

Disabling an IdP account does not automatically end local SaaS sessions. A Leaver recertification item may require app-specific revocation checks; never mark closed from HRIS `employmentStatus` alone.

### 19.3. Alternate Grant Paths Are Not Always Bugs

If one permission comes from both valid grant A and valid grant B, revoking A may succeed while the user retains access via B. Verification must evaluate **overall expected permissions** and know which grant was reviewed, avoiding false failures or false passes.

## 20. Dashboards and Campaign Governance

A helpful dashboard needs more than a donut percentage chart. It must show **scope, progress, overdue backlog, risk, and closed-loop completion**.

| Section | Recommended Display |
|---|---|
| Scope | Original/adjusted item counts, coverage, `as-of` |
| Reviewer progress | Valid decisions, undecided, due/overdue |
| On-time | On-time vs. scope, late decisions |
| Outcomes | KEEP, REVOKE, MODIFY, escalated |
| Remediation | Required, pending, verified, failed |
| End-to-end | Verified closed / in-scope |
| High-risk | Critical/high undecided and pending remediation |
| Ownership | Reviewer backlog, unassigned tasks |
| Data quality | Duplicates, unknowns, stale sources, target outages |
| JML | Mover/Leaver deltas, premature active grants |
| Workloads | Orphan principals, missing owners, credential/grant drift |

### 20.1. Actionable Backlog

An action table should list item ID, reviewer owner, target, risk tier, `dueAt`, state, blocker, next action, and escalation owner. Percentages matter only if operators know **what concrete step comes next**.

### 20.2. High-Risk Privileges Take Priority

Never prioritize strictly by volume. One overdue production admin privilege may outrank dozens of low-risk viewer tasks.

### 20.3. Track Trends Without Silently Changing Definitions

To compare month-over-month or quarter-over-quarter, preserve or announce changes in denominators, risk weights, completion states, target inventories, and deadline rules. Never call a jump from 80% to 95% real improvement if the new cycle dropped hard-to-review apps.

## 21. Data Model for Computing Completion Rates

A reporting dataset can include:

| Attribute | Purpose |
|---|---|
| `campaignId`, `snapshotId`, `reviewItemId` | Identifies cohort and item |
| `principalId`, `principalType`, `tenantId` | Entitlement holder |
| `targetSystemId`, `entitlementId`, `resourceScope` | Access under review |
| `reviewerId`, `reviewerAuthorityRef` | Validates decision authority |
| `inScope`, `exclusionReason`, `exclusionApprovedAt` | Governs denominator |
| `snapshotAt`, `dueAt`, `validDecisionAt` | Reporting cutoff and timeliness |
| `decisionType`, `decisionValidity` | KEEP/REVOKE/MODIFY and validity |
| `requiresRemediation` | Whether target change is needed |
| `remediationRequestedAt`, `remediationVerifiedAt` | Dispatch and verification evidence |
| `verifiedClosedAt` | Full-loop closure |
| `riskTier`, `classification`, `privileged` | Risk stratification |
| `sourceVersion`, `evidenceRef`, `policyVersion` | Provenance, audit, reproducibility |

### 21.1. Preserve Event History

An item might receive KEEP, get flagged for an SoD self-review, move to ESCALATED, receive REVOKE, and verify after two retries. Storing only final state obscures who decided what, when, and whether it was on time.

### 21.2. Reproducing Historical Reports

KPIs must tie to `snapshotId`, metric definition version, `as-of` timestamp, deadlines, exclusion rules, decision validity rules, and data sources. Yesterday's report must not mutate when today's events arrive if reproducibility at cutoff is required.

### 21.3. Report Viewing Permissions

Lists of privileged assignments are sensitive. Protect dashboards via RBAC/ABAC; never store tokens, passwords, secrets, or unneeded personal info in audits.

## 22. Sample SQL for the Four Core Rates

**PostgreSQL** example assuming each `reviewItemId` appears once per snapshot and decision/verification fields are validated upstream.

~~~sql
WITH scoped AS (
    SELECT
        review_item_id,
        due_at,
        valid_decision_at,
        requires_remediation,
        remediation_verified_at,
        verified_closed_at,
        risk_tier
    FROM recertification_items
    WHERE campaign_id = :campaignId
      AND snapshot_id = :snapshotId
      AND in_scope = TRUE
),
stats AS (
    SELECT
        COUNT(*) AS total_items,
        COUNT(*) FILTER (
            WHERE valid_decision_at IS NOT NULL
        ) AS decided_items,
        COUNT(*) FILTER (
            WHERE valid_decision_at IS NOT NULL
              AND valid_decision_at <= due_at
        ) AS ontime_items,
        COUNT(*) FILTER (
            WHERE requires_remediation = TRUE
        ) AS remediation_required,
        COUNT(*) FILTER (
            WHERE requires_remediation = TRUE
              AND remediation_verified_at IS NOT NULL
        ) AS remediation_verified,
        COUNT(*) FILTER (
            WHERE verified_closed_at IS NOT NULL
        ) AS verified_closed
    FROM scoped
)
SELECT
    total_items,
    decided_items,
    ontime_items,
    remediation_required,
    remediation_verified,
    verified_closed,
    ROUND(100.0 * decided_items
          / NULLIF(total_items, 0), 2) AS decision_pct,
    ROUND(100.0 * ontime_items
          / NULLIF(total_items, 0), 2) AS ontime_vs_scope_pct,
    ROUND(100.0 * remediation_verified
          / NULLIF(remediation_required, 0), 2) AS remediation_pct,
    ROUND(100.0 * verified_closed
          / NULLIF(total_items, 0), 2) AS verified_closure_pct
FROM stats;
~~~

**Limitation:** SQL alone does not prove reviewer authority, genuine target readback, or absence of superseded decisions. Verified states must come from trusted pipelines.

### 22.1. Avoid Duplicate Counts from Joins

One review item might have three approval events and four remediation attempts. Direct JOINs multiply rows and inflate `COUNT(*)`. Select one valid record per `reviewItemId`/snapshot or resolve exact event versions before aggregating.

### 22.2. Zero Denominator

`NULLIF` returns NULL rather than dividing by zero. Dashboards should show `N/A` instead of assuming 100% when no items exist in scope.

### 22.3. Risk Grouping

~~~sql
SELECT
    risk_tier,
    COUNT(*) AS total_items,
    COUNT(*) FILTER (
        WHERE valid_decision_at IS NOT NULL
    ) AS decided_items,
    COUNT(*) FILTER (
        WHERE verified_closed_at IS NOT NULL
    ) AS closed_items
FROM recertification_items
WHERE campaign_id = :campaignId
  AND snapshot_id = :snapshotId
  AND in_scope = TRUE
GROUP BY risk_tier;
~~~

Risk-tier ordering must come from the risk catalog rather than assuming alphabetical sort reflects severity.

### 22.4. Storing As-Of State

If reporting at 10:00, do not include verifications from 10:05. Build normalized tables using event-time cutoffs or snapshots to guarantee reproducible outputs.

## 23. Pseudocode for Reliable Progress Measurement

~~~text
function measureCampaign(campaignId, snapshotId, asOf):
    items = loadInScopeItems(campaignId, snapshotId, asOf)

    if items unavailable or scope unresolved:
        return METRIC_UNAVAILABLE_WITH_REASON

    total = uniqueCount(items.reviewItemId)
    decided = 0
    ontime = 0
    needsFix = 0
    fixVerified = 0
    closed = 0

    for item in items:
        if item.hasValidDecisionBy(asOf):
            decided += 1
            if item.validDecisionAt <= item.applicableDueAt:
                ontime += 1

        if item.requiresRemediationBy(asOf):
            needsFix += 1
            if item.hasTrustedTargetVerificationBy(asOf):
                fixVerified += 1

        if item.hasTrustedClosureBy(asOf):
            closed += 1

    return {
        decisionRate: ratioOrNA(decided, total),
        ontimeVsScope: ratioOrNA(ontime, total),
        remediationRate: ratioOrNA(fixVerified, needsFix),
        verifiedClosureRate: ratioOrNA(closed, total)
    }
~~~

This is pseudocode. Real systems must handle superseded decisions, lifecycle auto-revocations, exclusions, multiple grants, and concurrency.

### 23.1. Simple Invariants to Catch Bugs

When policy defines closed only after a valid reviewer decision:

~~~text
0 <= closed <= decided <= total
0 <= ontime <= decided <= total
0 <= fixVerified <= needsFix
~~~

If a campaign allows lifecycle auto-revoked dispositions to close without a reviewer decision, document the **exception definition** and adjust public invariants instead of silently calling auto-revoke a reviewer response.

### 23.2. Late-Arriving Events

A decision occurs at 09:59 before a 10:00 deadline, yet the data warehouse ingests it at 10:10. Policy must define whether on-time uses **trusted source decision timestamp** or ingestion time. Never trust client-backdated browser timestamps.

## 24. Case Study: 120-Entitlement Review Campaign

### 24.1. Campaign Data

A company reviews CRM, finance SaaS, and cloud roles. Snapshot contains 120 review items:

| Outcome | Items |
|---|---:|
| Valid KEEP decision | 74 |
| Valid REVOKE decision | 16 |
| Valid MODIFY decision | 10 |
| No valid decision yet | 20 |
| **Total** | **120** |

Among the 100 decisions, **90 were on time**. Among the 26 items needing remediation, **19 are verified**, 4 await target update, and 3 failed requiring escalation.

### 24.2. Four Core KPIs and Backlog

| KPI | Formula | Result |
|---|---|---:|
| Decision completion | 100 / 120 | **83.33%** |
| On-time vs. scope | 90 / 120 | **75.00%** |
| On-time among decided | 90 / 100 | **90.00%** |
| Remediation completion | 19 / 26 | **73.08%** |
| End-to-end closure | (74 + 19) / 120 | **77.50%** |
| Undecided items | 20 / 120 | **16.67%** |
| Unverified remediation | 7 / 26 | **26.92%** |

Example assumption: the 74 KEEPs passed required authority/SoD and verification steps. If any KEEP is invalid, end-to-end closure must be lower.

### 24.3. High-Risk Analysis

Suppose 30 items are high-risk, 24 decided—comprising 18 valid KEEPs and 6 REVOKE/MODIFY; 4 of 6 verified.

~~~text
High-risk decision completion = 24 / 30 = 80%
High-risk end-to-end closure = (18 + 4) / 30 = 73.33%
~~~

A dashboard showing only totals can hide unresolved production-admin rights. Display exact counts and accountable owners for every high-risk item.

### 24.4. Next Actions

1. Escalate **20 undecided items**, prioritizing critical/high-risk.
2. Reconcile **4 pending remediations** against targets.
3. Fix **3 failed remediations** and apply risk-appropriate containment.
4. Verify coverage of groups, local grants, direct ACLs, workloads, and guests.
5. Reconcile in-period Leaver/Mover rights against actual access.
6. Publish alongside snapshot, deadline, `as-of`, and metric version.

**Conclusion:** 100 reviewer decisions out of 120 items is not 100% completion; 19 verified remediations out of 26 actions is certainly not 100% closure.

## 25. Common Measurement Anti-Patterns

| Mistake | Consequence | Fix |
|---|---|---|
| Deleting unreviewed items from dashboard | Shrinking denominator | Frozen cohorts and audited exclusions |
| Counting task-opened as completed | No actual decision | Count valid decisions only |
| Counting REVOKE click as verified | Target may retain access | Readback remediation |
| Reporting overall completion only | Hides critical exposure | Break down by risk |
| Zero denominator displayed as 100% | Meaningless KPI | Show N/A and 0/0 counts |
| Using email instead of immutable ID | Mixes accounts | Stable ID and target namespace |
| Treating SCIM 200 as revoked | Local roles/sessions remain | Effective access evidence |
| Auto-KEEP on overdue | Masks missing reviewers | Published escalation/default rules |
| Editing `dueAt` post-campaign | Inflates on-time rate | Keep original/current deadlines |
| Not measuring coverage | Misses hard-to-integrate systems | Inventory and scope gaps |
| Ownerless workloads | Orphan grants | Owner-based recertification |
| Admin self-review without SoD | Decisions lack validity | Independent reviewers |
| Adding KPIs with different denominators | Nonsensical results | State exact numerators/denominators |
| Unprotected dashboard reads | Leaks sensitive privileges | RBAC/ABAC on reporting |

### 25.1. Completion Is Not Correctness

A reviewer clicking KEEP on everything before the deadline can achieve 100% decisions without being right. Inspect overbroad rights, SoD, owners, classification, and decision quality.

### 25.2. Never Optimize Numbers by Dropping Scope

Raising completion by dropping cloud IAM or service principals in the next cycle does not prove reduced risk. Comparisons must account for coverage, cohorts, risk profiles, and calculation rules.

## 26. Test Matrix for Completion Rate Measurement

| Scenario | Outcome |
|---|---|
| 120 items, 100 valid decisions | 83.33% decision |
| 90/120 on-time decisions | 75% on-time vs. scope |
| 90/100 on-time decisions | 90% among decided |
| 19/26 remediation verified | 73.08% |
| 74 valid KEEPs, 19 remediation verified | 77.5% end-to-end |
| Entire campaign denominator 0 | N/A, never auto-100% |
| Zero items need remediation | Remediation N/A |
| One item has multiple attempt events | Do not multiply item |
| Reviewer only opened task | Not counted as valid decision |
| Unauthorized reviewer | Not counted as valid decision |
| Self-review violating SoD | Escalate, do not count valid |
| REVOKE decided yet target still ACTIVE | Decision may complete; closure incomplete |
| Group removed yet local role remains | Not verified per expected state |
| KEEP missing approval evidence | Not auto-verified |
| Overdue item hidden in UI | Still remains in denominator |
| Unapproved exclusion | Does not shrink scope |
| Verified duplicate | Adjusted with audit |
| Leaver revoked pre-review | Dedicated lifecycle disposition |
| Joiner adds access to rolling cohort | Updates per cohort rule |
| Joiner adds access to frozen cohort | Separate delta, never quietly alter baseline |
| Reviewer task holds 20 entitlements | Count at exact item granularity |
| Decision event arrives late | Follows trusted-time policy |
| Deadline extended | Preserves original and revised `dueAt` |
| Unreviewed critical item | Surfaces in critical backlog |
| Reviewer missing owner | Not silently dropped from scope |
| Source outage | UNKNOWN never turns into VERIFIED |
| Two tenants share local ID | Proper namespace separation |
| Ownerless service principal | Blocked/escalated |
| Report as-of 10:00 | Excludes 10:05 events |
| Metric definition changes | Versioned, never mixed |
| Multiple grants provide same right | Evaluates effective access and source grants |

### 26.1. Synthetic Fixture Testing

Build fixtures containing KEEP, REVOKE, MODIFY, missing reviewers, invalid decisions, pending remediation, exclusions, lifecycle auto-revoked items, and failing sources. Cross-check manual calculations against SQL and metric services for consistency.

### 26.2. Deadline Boundaries

Distinguish decisions exactly at `dueAt`, one second after `dueAt`, and late-arriving decision events. Timezones and timestamp sources must be defined consistently; never alter production clocks during tests.

### 26.3. Dashboard Security

A tenant A reviewer must not view tenant B admin/credential lists. Test authorization and scoping on reporting APIs, not only UI pages.

## 27. Operational Checklist for Measuring Completion

1. **Unit:** Is an item an entitlement/grant or a reviewer task?
2. **Campaign:** Are ID, owner, `dueAt`, and scope clear?
3. **Inventory:** Does it cover SaaS local roles, cloud, ACLs, and service principals?
4. **Snapshot:** Are original cohort and `snapshotId` locked?
5. **Denominator:** Do exclusions carry approval and audit?
6. **Cohort delta:** Are Joiner/Mover/Leaver handled transparently?
7. **Reviewer:** Are authority and SoD checked?
8. **Decision validity:** Do KEEP/REVOKE/MODIFY meet full criteria?
9. **Timeliness:** Are original/current deadlines and trusted decision timestamps preserved?
10. **Remediation:** Are items needing target changes identified accurately?
11. **Verification:** Are API successes kept separate from readback?
12. **Closure:** Do KEEP, REVOKE, and MODIFY close per individual rules?
13. **Coverage:** Is 100% campaign never confused with 100% inventory?
14. **High-risk:** Are pending critical items prioritized?
15. **Risk weights:** If used, are they published and versioned?
16. **Unknown:** Are source outages/stale data prevented from turning into success?
17. **IdP/SSO:** Is login success kept distinct from authorization?
18. **SCIM:** Are Group/User updates kept distinct from local grant checks?
19. **RBAC/ABAC:** Are roles/attributes/resource scopes and inherited access evaluated?
20. **Workload:** Do non-human principals have owner/entitlement reviews?
21. **JML:** Are Leaver/Mover revocations executed without waiting for campaigns?
22. **Audit:** Are decision time, actor, evidence, `sourceVersion`, and correlation stored?
23. **SQL:** Are event joins prevented from duplicating items?
24. **Reporting:** Are `as-of` timestamps and metric definition versions shown?
25. **Metrics:** Are numerators/denominators displayed and N/A used properly?
26. **Dashboard:** Are open, overdue, remediation error, and verified counts shown?
27. **Escalation:** Are reviewer/target owners accountable for backlogs?
28. **Testing:** Are duplicates, exclusions, deadlines, stale tokens, and drift tested?
29. **Security:** Is report visibility restricted by tenant/classification?
30. **Governance:** Do formula/scope changes require approval and publication?

## 28. Summary

**Measuring completion rates in Access Recertification** must begin by defining **counting units, scope, and denominators**—not with a percentage donut chart. A campaign should report separately:

- **Decision Completion Rate:** share of items with valid decisions.
- **On-Time Completion Rate:** share of timely decisions against the published denominator.
- **Remediation Completion Rate:** share of actionable decisions executed and verified.
- **End-to-End Verified Closure Rate:** share of items completing the entire review loop per policy.
- **Coverage and Risk Breakdown:** share of access included in the campaign and critical remaining backlog.

Connecting **JML, IdP, SSO, SCIM, RBAC/ABAC, service account owners, and target reconciliation** ensures metrics reflect **actual access**, not merely portal clicks.

**Remember:** high completion does not guarantee remaining access is right. Require **proper denominators, valid decisions, clear deadlines, and target modification/revocation evidence**. Never equate **a reviewer clicking a button** with **residual access having vanished**.
