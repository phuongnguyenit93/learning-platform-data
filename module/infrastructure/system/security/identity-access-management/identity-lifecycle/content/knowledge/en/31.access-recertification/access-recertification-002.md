# Recertification Cycles in Access Recertification and IAM Identity Lifecycle Management

A **recertification cycle** is the recurring interval and process used to **re-confirm whether granted access rights remain appropriate for current duties, relationships, resources, and policies**. In Identity and Access Management (**IAM/IGA**), a single approval at grant time is not enough to guarantee access stays valid months later. Employees may change departments, projects end, partner contracts expire, or application permissions change outside standard processes.

For example, an enterprise reviews production administration groups more frequently than internal document reading groups. Each cycle gathers evidence on actual entitlements, routes items to authorized reviewers, records **Keep / Revoke / Change / Exception** decisions, and verifies revocation actions at the target systems. **Completing the confirmation click does not mean completing access revocation.**

Within the **Joiner–Mover–Leaver (JML)** identity lifecycle module, the recertification cycle is a control layer that **detects and remediates residual access** alongside event-driven provisioning and deprovisioning. It must coordinate **IdP, SSO, SCIM, RBAC/ABAC, service accounts, approvals, auditing, and account reconciliation**.

## 1. How Does Recertification Differ from Initial Provisioning?

| Activity | When It Occurs | Primary Question | Output |
| --- | --- | --- | --- |
| **Access request / approval** | Before granting new access | Is there sufficient basis *to grant*? | Approve/Reject, followed by provisioning |
| **Access recertification** | On a cycle or trigger | Is *existing* access still needed and valid? | Keep/Revoke/Change/Exception |
| **Reconciliation** | Periodically or by event | Where does desired state differ from observed state? | Discrepancies and remediation actions |
| **Joiner workflow** | Starting a relationship | Which accounts/roles are needed from effective date? | Controlled provisioning |
| **Mover workflow** | Changing job, department, or project | Which access to add, which to remove? | Recompute and deprovision |
| **Leaver workflow** | Ending a relationship | How to block every unjustified access path? | Disable/revoke and verify |
| **Authorization runtime** | On every resource request | Is the subject allowed this action right now? | Permit/Deny at PEP |

**Review cycles do not replace immediate action on Leavers or compromised accounts.** Once someone is known to have left, do not wait for the quarterly certification campaign to revoke access.

## 2. What Does a “Cycle” Include?

A cycle is not merely a start date and an end date. A design must define:

- **Cadence:** initiation frequency, such as monthly, quarterly, or per risk policy.
- **Coverage:** which identities, applications, groups, roles, direct entitlements, and workloads are in scope.
- **Snapshot date:** the point in time access data is captured and source freshness.
- **Reviewer:** the party with authority to confirm business need and scope.
- **Decision deadline:** the deadline to complete evaluations.
- **Remediation deadline:** the deadline to execute revocation or modification decisions.
- **Exception validity:** how long approved exception access is permitted.
- **Evidence retention:** how long evidence is retained per policy.
- **Follow-up:** verifying results, resolving open items, and planning the next cycle.

Each component needs a clear owner and rules. For instance, the **campaign close date** must never be used to hide items marked Revoke that still retain active access.

## 3. Choosing Risk-Based Cadence, Not One Universal Schedule

There is no fixed cycle suited to every organization and every entitlement. Frequency should be based on **sensitivity, blast radius, abuse potential, staff/project turnover, revocation automation level, and applicable control requirements**.

| Access Group | Illustrative Cadence Example | Rationale |
| --- | --- | --- |
| **High privilege** | Monthly or more frequently by risk | Admin operations have a large blast radius |
| **Sensitive data** | Quarterly per policy | Data exposure risk from excess access |
| **Standard business access** | Quarterly or semi-annually | Needs are relatively stable yet still change |
| **Low-risk access** | Semi-annually or annually if assessment allows | Optimizes review cost |
| **Partner/contractor** | Per contract, project, and periodic cycle | Relationship sources change outside HR |
| **Service/workload identity** | By credential age, owner, and privilege level | Machine accounts rarely link to HR and easily become orphaned |
| **Break-glass** | Availability and custody checks on a dedicated schedule | Infrequently used but highly sensitive privileges |

**The intervals above are design examples, not legal requirements or universal standards.** Organizations must set schedules based on their specific policies and obligations. A 30-minute JIT privilege still requires immediate termination control rather than waiting for recertification.

Certain events should trigger **event-driven** reviews regardless of schedule: manager change, Mover, contract change, role permission expansion, group granted production privileges, orphan account detection, or suspected credential exposure.

## 4. Categorizing Campaign Scope

A cycle can be organized across multiple dimensions:

| Structure | Who Sees What? | Strength | Limitation |
| --- | --- | --- | --- |
| **By identity** | All entitlements of one person | Manager understands overall duties | Technical entitlement names need interpretation |
| **By application** | Accounts and roles in a system | Application owner knows system risk | May lack JML cross-checking |
| **By group** | Direct/nested/effective membership | Group owner sees group scope | Groups may map to multiple roles |
| **By privileged role** | Admins, approvers, secret access | Prioritizes high blast radius | Does not cover standard access |
| **By resource** | Who can access a dataset/project | Data owner controls the right resource | Requires accurate catalog and owners |
| **By partner/workload** | Non-HR account permissions | Addresses contracts and service owners | Owner metadata may be missing |

An overall cycle may combine campaigns. **Never assume that reviewing a group means every direct entitlement at the application has been reviewed.** ACLs, local roles, and inherited memberships must be reconciled.

## 5. Cycle Process Architecture

```mermaid
flowchart TD
    A[Schedule by risk and policy] --> B[Select scope and owners]
    B --> C[Collect observed entitlements at targets]
    C --> D[Link identities and JML status]
    D --> E[Create snapshot, campaign, and review items]
    E --> F[Route to authorized reviewers]
    F --> G{Decision}
    G -->|Keep| H[Store retention rationale]
    G -->|Revoke/Change| I[Create remediation]
    G -->|Exception/Investigate| J[Owner, reason, expiry, and escalation]
    I --> K[Deprovision via connector/API]
    K --> L[Readback and negative authorization test]
    L --> M{Access changed?}
    M -->|Yes| N[Verified remediation]
    M -->|No| O[Escalate and investigate]
    H --> P[Close eligible items]
    J --> P
    N --> P
    O --> P
    P --> Q[Audit, metrics, and next cycle]
```

**Decision completion** and **remediation completion** must be stored as separate states; otherwise reports might announce “100% review complete” while an admin privilege slated for revocation still works.

## 6. Preparing Data Before the Snapshot Date

Data quality determines recertification value. Before launching a campaign:

1. Pull accounts/roles/groups/ACLs from **target systems**, not just the list of entitlements IAM expects to have granted.
2. **Correlate** target accounts with stable identity IDs; distinguish secondary accounts and service identities.
3. Attach **Joiner–Mover–Leaver** status, manager, owner, department, and contract from authoritative sources.
4. Expand **nested groups**, role hierarchies, and direct permissions where supported by tooling.
5. Display **effective permissions** or explain grant paths, e.g., user → child group → parent group → ERP role.
6. Identify resource owner, data classification, tenant, environment, and risk level.
7. Identify original approvals, time-bound exceptions, and unowned entitlements.
8. Record timestamps, sync status, and data sources so reviewers know freshness.
9. Handle uncorrelated accounts as risk exceptions; **do not auto-assign them to the closest-named identity**.

**Last login/last used** information helps evaluation but does not prove whether access is needed. Break-glass accounts may rarely be used yet must remain; conversely, frequently used old access may no longer be valid after a Mover event.

## 7. Snapshots and Access Changing Mid-Cycle

Campaigns typically capture entitlements at `T0`, while JML events continue during review. Prevent **stale review decisions**.

Example:

- **T0:** Lan holds role `invoice-approver`; review item is pending.
- **T1:** HRIS reports Lan transferred to Analytics; IAM revokes the Finance role.
- **T2:** Reviewer opens the T0 snapshot and clicks **Keep**.
- **Error:** the system re-grants the Finance role because of a Keep decision on stale data.

**Keep is not an approval to re-grant already revoked access.** Before modifying resources, read current state and check lifecycle, policy, and version. If the snapshot differs from current state, the item should display a warning, trigger re-evaluation, or close as already handled, per workflow.

A campaign can keep an immutable snapshot for audit while using **current observed state** for remediation; never overwrite historical evidence to hide changes.

## 8. Reviewers Need Authority and Context

| Reviewer | Suitable For | Limitation |
| --- | --- | --- |
| **Line manager** | Confirming what duties an employee still performs | May not understand technical permissions |
| **Application owner** | Explaining roles and application capabilities | May not know individual day-to-day needs |
| **Data/resource owner** | Resource scope and data validity | Needs identity and duty linkage |
| **Group owner** | Accuracy of group membership and rules | May miss direct entitlements |
| **Security/IAM** | Checking policy, SoD, and risk | Not necessarily the business owner |
| **Partner sponsor** | B2B contracts and accounts | Must verify actual app access |
| **Workload owner** | Job/service purpose and API scope | Needs clear credential/secret inventory |

Reviewers must understand **what actions a specific entitlement grants**, on which environments/resources, and why the beneficiary still needs it. Clicking Keep on hundreds of items without seeing permission descriptions does not produce strong evidence.

If a reviewer becomes a Mover or Leaver, reviewer assignments must be transferred through an authoritative mechanism. Never allow a former manager to keep reviewing using an active session.

## 9. Decisions Within Each Cycle

| Decision | Meaning | Next Step |
| --- | --- | --- |
| **Keep / Certify** | Access remains valid | Record rationale, owner, duration, and next review |
| **Revoke** | Access is no longer needed | Deprovision at source and target, readback |
| **Change scope** | Still needed but overly broad | Downgrade role, restrict tenant/project/actions |
| **Exception** | Unusual access needed for a limited time | Owner, reason, approval, expiry, post-check |
| **Investigate** | Insufficient data to conclude | Assign investigation and time-bound escalation |
| **Overdue / No response** | No decision recorded | Handle per risk policy, never default to Keep |

**Revoke is a governance decision; access is truly gone only when deprovisioning and target authorization reflect the new state.** If tokens/sessions still accept old privileges, take measures suited to the architecture and risk.

## 10. Decision SLAs and Remediation SLAs

A sound cycle separates the **review SLA** from the **excess-access remediation SLA**:

- **Review SLA:** time limit for the approver to make a decision.
- **Escalation SLA:** time before routing to an alternate when a reviewer does not respond.
- **Remediation SLA:** time for the system to enforce a Revoke/Change decision.
- **Verification SLA:** time to read back and test effective access.
- **Exception SLA:** period within which an exception holder must be re-evaluated.

For example, a reviewer chooses Revoke for `cloud-admin` on day 5, but the connector fails until day 15. The campaign may have recorded the decision, yet it **must not be marked verified revocation**. Failures must alert and have an owner based on sensitivity.

**Do not treat silence as approval.** Policy may specify escalation or access restriction on non-response, but operational impact and safety rules must be considered.

## 11. Tying Recertification Cycles to Joiners

At **Joiner**, IAM computes baseline entitlements from verified relationships and roles, potentially via RBAC/ABAC. The first cycle after onboarding should verify:

- The identity is linked to the right accounts/tenants.
- Birthright roles do not exceed what is necessary.
- Sensitive access has valid approvals and proper owners.
- Effective dates align with relationship start dates.
- Secondary accounts or credentials created during onboarding are governed.
- SCIM/connectors actually provisioned accurately at the target.

Periodic review can detect overly broad roles or misprovisioned accounts. Even so, **do not delay checking entitlements right after provisioning just to wait for the first cycle**; initial verification remains a separate requirement.

## 12. Tying Recertification Cycles to Movers

**Mover** changes desired access: new privileges may be granted while old ones remain unremoved. Recertification must detect **role accumulation**, including through nested groups and direct grants.

| Mover Event | Signal in Review | Action |
| --- | --- | --- |
| Finance to Analytics | Still holds `invoice-approver` | Revoke in ERP and check SoD |
| Project A to B | Project A ACL/repo access still active | Remove A access, keep valid B access |
| Operator to Auditor | Still holds production operator role | Revoke privileges and related sessions |
| 7 days left in handover | Old access not yet expired | Time-bound exception with owner |
| Manager tenure ends | Still holds account approval rights | Change role and approval delegation |

**Mover events must trigger immediate workflow-driven revocation**, while recertification acts as a safety net detecting drift if a workflow fails or out-of-band access was granted.

## 13. Tying Recertification Cycles to Leavers

Leavers must be processed **at the termination timestamp**, independent of monthly/quarterly schedules. Subsequent recertification helps uncover residual access:

- IdP account disabled yet SaaS account remains active.
- AD group removed yet ERP role remains assigned locally.
- SSO/RP sessions or refresh/access tokens can still call APIs.
- API keys or secondary accounts exist independently of SSO.
- Expired-contract partner still sits in a B2B group.
- Departed person's credentials are still used in an automation job.
- Orphan accounts lack an authoritative identity/owner.

**SCIM `active=false` does not automatically terminate every app and session**, and self-contained JWTs can persist until expiry without revocation or current-state checks. Reviews must therefore inspect **actual access capability** and include negative authorization tests for sensitive systems.

## 14. IdP, SSO, SCIM, and Effective Entitlements

```mermaid
flowchart LR
    HR[HRIS / Contract / Workload Registry] --> IAM[IAM/IGA: desired rights and JML]
    IAM --> IDP[IdP / AD: account, group]
    IAM --> SCIM[SCIM/connector]
    SCIM --> APP[Target apps: roles, ACLs]
    IDP --> SSO[SSO / OIDC / SAML]
    SSO --> APP
    APP --> REV[Observed entitlements]
    IDP --> REV
    REV --> CAMP[Recertification campaign]
    CAMP --> REM[Remediation and readback]
    REM --> APP
    REM --> IAM
```

**IdP/SSO** provides authentication and may carry group claims; **SCIM/connectors** manage accounts/groups and entitlements within their capabilities; **RBAC/ABAC/PBAC** enforces resource access; **IGA** orchestrates recertification. Permissions observed at the IdP do not necessarily reflect all local roles at SaaS targets.

**An OIDC ID token is not an access token for API calls.** When review detects residual access, remediate authorization at the resource server by audience, scope, and current permissions rather than only removing an IdP claim.

## 15. Recertification for Privileged Access

Sensitive entitlements require stricter cadence, reviewers, and evidence:

- Domain/tenant administrator, cloud owner, database admin.
- Roles able to alter policies, grant permissions, or delete audits.
- Permissions to export full sensitive datasets.
- Payment approval or financial limit rights.
- Secret vault or production break-glass access.
- Privileges granted via JIT/PAM, including **eligibility** to request access.

Distinguish **eligible-to-activate rights** from **currently active rights**. Even if a JIT role is not active at snapshot time, someone who remains eligible can become an admin when conditions allow; eligibility also requires review.

**Separation of Duties (SoD)** must be evaluated over the effective permission set. A person belonging to two conflicting groups via nesting may violate SoD even if each group individually passed review.

## 16. Partner Identities and Contracts

Partners/contractors often do not share the same HRIS as employees. The recertification cycle should tie to:

- Is the **sponsor** still accountable?
- Are the **Partner ID/tenant/contract ID** still valid?
- Does the user still belong to the assigned project/contract?
- Does access expiration exceed the contract end date?
- Is there access beyond the shared data boundary?
- Are accounts authenticated by the partner IdP still accepted by internal apps?
- Are there unrevoked direct entitlements, groups, or API keys?

Do not rely solely on the partner disabling accounts on their side. **The resource-owning organization must proactively evaluate and revoke B2B access** when grounds no longer exist.

## 17. Service Accounts and Workload Recertification

**Service/workload identities** have a different lifecycle than employees. Key review fields include:

| Attribute | Review Question |
| --- | --- |
| Workload ID | Is the identity bound to a service actually operating? |
| Owner | Is there a current accountable person/team? |
| Purpose | Does the function still require this access? |
| Environment | Are staging tokens usable outside staging? |
| Scope | Restricted strictly to read/write the right resources? |
| Credential | Appropriate expiry, rotation, or managed identity? |
| Dependency | If revoked, which jobs are impacted? |
| Recent activity | Does activity match expected workload behavior? |
| Human access | Who can retrieve secrets or modify the workload? |

Do not automatically delete a service account simply because the engineer who created it became a Leaver. **Transfer ownership**, revoke personal access to secrets/CI-CD, and evaluate technical permissions by dependencies to ensure no unowned credentials exist.

## 18. Periodic Review vs. Event-Driven Review

**Periodic review** runs on a schedule, creating consistent control checkpoints and evidence. **Event-driven review** occurs upon significant changes.

| Event | Additional Review/Certification Trigger |
| --- | --- |
| Application role permissions change | Re-evaluate everyone holding the expanded role |
| Mover to a sensitive group | Review old access and new privileges |
| Partner contract changes | Verify tenant, scope, and term |
| Resource changes owner or classification | Reassign reviewer and evaluate access |
| Service account changes owner | Review credentials and scope |
| Group nested into a privileged group | Analyze all effective members |
| Orphan privilege detected | Investigate and revoke per policy |
| Credential incident or insider risk | Assess/revoke immediately without waiting for schedule |

Combining both mechanisms reduces **gaps between cycles**. Avoid generating endless duplicate campaigns without capacity to process them; enforce deduplication, versioning, and ownership rules.

## 19. Reconciliation and Post-Review Verification

```text
desired = valid access per identity + JML + role + approval + exception
observed = actual access at IdP/AD + SaaS + ACL + group nesting

excess  = observed - desired
missing = desired - observed
```

This is a logical model; implementation must account for indirect rights, runtime ABAC, inherited roles, sessions/tokens, and technical privileges. Before removing an entitlement that may have dependencies, engage the owner and an appropriate transition plan, while unjustified access must be handled according to risk level.

Post-review procedure:

1. Record decisions bound to **identity/account/resource/entitlement IDs** and snapshot.
2. Verify the request has not been superseded by a newer JML event.
3. Execute revoke/change at the **primary authoritative source** to prevent automatic re-sync.
4. Check connector response and actual target state.
5. Attempt disallowed access denial checks where high security requires it.
6. Address active sessions/tokens per platform capability.
7. Close verified remediation or log blockers with owner/SLA.
8. Retain history so subsequent cycles do not lose track of drift.

**HTTP 200/204 from a connector is not enough to prove effective access ended**, especially when applications use caches or hold existing sessions.

## 20. Avoiding Rubber-Stamping and Review Fatigue

A campaign with thousands of items can push reviewers to bulk-select Keep without inspection. To raise quality:

- **Group items by risk** and prioritize privileged access and sensitive data.
- Provide business names, role mappings, owners, and original grant reasons.
- Highlight JML changes, last-used signals, and expiries (if data is reliable).
- Display nested groups, direct permissions, and tenant scope.
- Restrict bulk approval for sensitive entitlement groups.
- Require reviewer justification for unusual access or exceptions.
- Sample Keep decisions to detect rubber-stamping.
- Monitor reviewers with abnormally high Keep rates, but **do not conclude misconduct from statistics alone**.
- Optimize item counts and provide information access so reviewers understand context.

**Do not treat fewer revocations as the goal.** The goal is accurate, justified decisions and remediating genuine excess access.

## 21. Auditing, Evidence, and Metrics

A recertification record should contain: **campaign ID, scope, snapshot timestamp, data sources, identity/account/entitlement/resource IDs, reviewer, decision, rationale, policy version, timestamps, remediation commands, readback, and final state**.

Do not log passwords, refresh/access tokens, cookies, API keys, private keys, or unnecessary personal information. Integrity and retention must be protected per policy.

| Metric | What It Reflects |
| --- | --- |
| **Certification coverage** | Percentage of in-scope entitlements examined |
| **Decision completion rate** | Percentage of items with valid decisions |
| **Verified revocation rate** | Percentage of Revoke items removed at the target |
| **Remediation latency** | Time from Revoke to successful readback |
| **Overdue review items** | Reviewers/campaigns behind SLA |
| **Exception overdue** | Expired exception entitlements |
| **Mover excess entitlements** | Old access remaining after job change |
| **Leaver residual-access count** | Access paths remaining after termination |
| **Orphan entitlement count** | Access not linked to an identity/owner |
| **Privileged review coverage** | Coverage of high-risk entitlements |
| **Repeat finding rate** | Drift reappearing across multiple cycles |
| **Review decision quality** | Percentage of sampled decisions with sound justification |

**Achieving 100% decision completion with only 60% verified revocation means the control objective is incomplete.** Reports must separate review progress from revocation progress.

## 22. A 12-Month Scheduling Example

Example where an organization selects a schedule from its own risk assessment:

| Milestone | Illustrative Work | Focus |
| --- | --- | --- |
| Month 1 | Privileged roles and admin groups | Owners, SoD, JIT eligibility |
| Month 2 | Remediation + prior-cycle verification | Residual access needing closure |
| Month 3 | Sensitive data and ERP access | Data owners, scope, expiry |
| Month 4 | B2B and contract access | Sponsors, partner tenants |
| Month 5 | Service accounts and credentials | Workload owners and scope |
| Month 6 | Business application access | Unneeded roles |
| Months 7–9 | Repeat high-risk groups per results and policy | Privileges and sensitive data |
| Months 10–12 | Complete annual cycle, check exceptions, improve | Coverage, SLAs, updated policies |

The schedule above is a **governance illustration**, not a mandatory cadence standard. High-risk admin groups may require multiple reviews within the same 12 months; event-driven reviews occur at any time.

## 23. Recertification Cycle Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Unauthorized reviewer | Cannot certify item |
| Stale snapshot, user already Mover | Keep does not re-grant old access |
| User becomes Leaver mid-campaign | Access not kept; revoked per JML |
| Connector fails during Revoke | Remediation item remains unverified |
| Group contains nested groups | Review displays effective membership |
| Dynamic group has faulty rule | Evaluate source policy as well, do not just remove manually |
| Privileged role gains entitlements | Event-driven re-review due to permission change |
| Partner contract expires | B2B access revoked without waiting for schedule |
| Ownerless workload | Investigate with SLA, avoid auto-Keep |
| Unresponsive reviewer | Escalate per policy, no auto-Keep |
| Access revoked yet session still works | Negative test detects residual access |
| Campaign has 100% decisions but 20% pending revokes | Report remediation progress separately |

## 24. Self-Check Questions

**Scenario A:** A company chooses quarterly reviews. Does an employee leaving mid-quarter keep access until the next review date? **No.** Leaver must trigger event-driven revocation.

**Scenario B:** A reviewer selects Revoke, SCIM returns success, yet ERP still has a local role. Is it done? **No.** ERP reconciliation and readback are required.

**Scenario C:** A user became a Mover and lost their old group, yet a reviewer clicks Keep on an old snapshot. What should IAM do? **Do not re-grant access**; check current state and version.

**Scenario D:** An admin group is rarely used. Should it be auto-deleted based solely on last login? **No.** Check its purpose, owner, and privilege mechanism.

**Scenario E:** A service account has no owner; review is assigned to the HR manager of the departed creator. Is that sufficient basis? **No.** Identify the workload owner and current dependencies.

**Scenario F:** A campaign has decisions for all items, yet some deprovisioning commands are failing. Can revocation completion be declared? **No.** Separate Decision completed from Verified remediation completed.

## Key Takeaways

A **recertification cycle** is a mechanism to **re-evaluate granted access on a controlled schedule or event**, combining **risk-based cadence, snapshots, authorized reviewers, justified decisions, remediation, readback, and auditing**. It **supplements rather than replaces real-time Joiner–Mover–Leaver**. Connecting **IdP/SSO, SCIM/connectors, RBAC/ABAC, service identities, and reconciliation** detects excess, privileged, and residual access; **only when actual access is verified as changed is a revocation decision considered complete**.
