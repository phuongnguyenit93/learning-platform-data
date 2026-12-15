# Review Decisions in Access Review and IAM Identity Lifecycle Management

## 1. What Is a Review Decision?

A **review decision** is the formal conclusion reached by an authorized person or mechanism regarding **an existing access right** during an **Access review (access certification/recertification)** cycle. The decision answers: **is this entitlement still necessary, tied to the right person, right resource, right scope, and policy-compliant at review time?**

For example, a review campaign surfaces that employee Lan holds `customer.export` in the CRM. Lan transferred from Sales to Finance. The reviewer must decide to **revoke** this permission if no job justification remains—never clicking **Approve/Certify** merely because Lan is still employed.

A review decision must bind to **subject, entitlement, resource, scope, grant provenance, data version, rationale, reviewer, and timestamp**. It is not merely a UI button label or a generic confirmation email.

This lesson belongs to the **Access review** chapter of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**, covering **Joiner–Mover–Leaver (JML)** identity lifecycle management: proofing, account creation, access provisioning, review, updating, and revocation upon relationship changes. It integrates **IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing** to curb **residual access**.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **review decisions** from **access request approvals**, runtime API authorization decisions, and provisioning results.
2. Understand **Retain/Certify, Revoke, Modify, Investigate, Escalate, Exception** options and when to use each.
3. Verify **reviewer authority**, independence, SoD, and business evidence.
4. Accurately interpret **effective permissions**, direct grants, nested groups, inherited roles, and resource scopes.
5. Design decisions with **snapshots/versions** to avoid certifying stale data.
6. Translate decisions into **remediation/fulfillment**, tracking readbacks, failures, and residual access.
7. Apply decisions across **Joiner–Mover–Leaver, contractors, and non-human identities**.
8. Design audits, metrics, test cases, and runbooks for access review campaigns.

## 2. How Review Decisions Differ from Access Request Approvals

Both workflows may show an **Approve** button, yet they differ fundamentally:

| Dimension | Access Request Approval | Review Decision in Access Review |
|---|---|---|
| **Question** | Should a requested new/changed entitlement be granted? | Should existing access continue to be held? |
| **Trigger** | User, manager, JIT request, or Joiner flow | Scheduled campaign, role shift, risk event |
| **Target** | Desired new entitlement or change | Existing account/role/permission/grant |
| **Typical outcome** | Approve/Deny/Conditional | Retain/Revoke/Modify/Investigate |
| **Execution** | Provisions access if approved | Controlled retention, revocation, or adjustment |
| **Primary risk** | Over-provisioning, wrong recipient | Certifying excess rights or failing to revoke |
| **Required evidence** | New need, policy, owner, duration | Provenance, usage, live relationship, effective rights |
| **Effect** | Approval alone does not create a grant | Review decision alone does not mutate grants |

**Review decisions never replace runtime authorization.** Access certified today must still be denied tomorrow if the employee becomes a Leaver, a JIT grant expires, or a resource moves tenants. APIs must evaluate **subject–action–resource–context** at execution time.

### Access Review Is Not Just “Renewing Access”

Reviews must uncover **excess privileges, direct grants, overbroad roles, orphaned accounts, SoD conflicts, stale group memberships, and ownerless rights**—not rubber-stamp every observed entitlement.

## 3. Targets of a Review Decision

Review items may represent:

- **User → Role assignment:** Lan holds role `FINANCE_READER`.
- **User → Group membership:** Lan belongs to `CRM_SALES_EXPORT`.
- **User → Direct permission:** Account holds direct database `SELECT`.
- **User → Privileged eligibility:** Employee is eligible to activate admin via PAM/PIM.
- **User → Active JIT grant:** Time-bound grant currently active.
- **Account access:** Should a local SaaS account still exist?
- **Workload → Cloud role:** Service principal holds production bucket read.
- **Contractor → Project access:** Guest retains active contract/sponsor?
- **Relationship → Resource:** Is someone still a project editor or document owner?
- **Delegation:** Should someone still approve on another’s behalf?

### Anatomy of a Review Item

| Field | Meaning |
|---|---|
| **subjectId / accountId** | Who holds access in IAM and target systems |
| **relationshipId / ownerId** | Underlying employment relationship or workload owner |
| **targetSystem / tenantId** | Target system and tenant boundary |
| **entitlementId** | Concrete role/group/permission/grant |
| **action / resourceScope** | Permitted actions and target resources |
| **grantSource** | Baseline role, request, exception, direct grant, or JIT |
| **effectiveFrom / Until** | Access validity window |
| **riskClassification** | Risk, data sensitivity, privilege level |
| **observedState / observedAt** | Live target state and observation timestamp |
| **desiredState** | Expected access per JML, policy, and approvals |
| **reviewItemVersion** | Concurrency guard against mid-flight edits |
| **reviewerId** | Authorized person or system making the decision |
| **decision / reasonCode** | Conclusion and rationale |
| **remediationState** | Progress of re-grant, scope reduction, or revocation |

**Never review role names alone.** Groups can inherit from other groups; accounts hold out-of-IAM direct grants; a read entitlement may translate to tenant-wide export if the app maps it differently than assumed.

## 4. Where Review Decisions Sit in the Access Review Lifecycle

A typical cycle:

~~~mermaid
flowchart TD
    S[Start campaign or event-triggered review] --> INV[Inventory accounts, roles, entitlements]
    INV --> SNAP[Snapshot and compute effective permissions]
    SNAP --> ASSIGN[Assign authorized reviewers]
    ASSIGN --> EVID[Present evidence + risk]
    EVID --> DEC{Review decision}
    DEC -->|Retain| CERT[Justified certification]
    DEC -->|Revoke| REV[Remediation: remove entitlement]
    DEC -->|Modify| MOD[Adjust scope/role/expiry per policy]
    DEC -->|Need info/Escalate| WAIT[Investigate, supplement, escalate]
    WAIT --> EVID
    REV --> CHECK[Target readback and access validation]
    MOD --> CHECK
    CERT --> VALID[Retain access and schedule next cycle]
    CHECK --> OUT{Desired matches observed?}
    OUT -->|No| FIND[Finding, owner, SLA, compensating control]
    OUT -->|Yes| DONE[Closed with evidence]
    VALID --> DONE
~~~

**Decisions are mid-workflow milestones**, not sole closure proof. Revoke/Modify requires **remediation and verification**. Retain requires **justification, reviewer authority, and absence of newer invalidating events**.

### Two Independent State Axes

- **Review status:** Unreviewed, approved, rejected, needs info, overdue.
- **Access/remediation status:** Still active, removing, removed, modified, failed, or partially removed.

Conflating these two leads dashboards to show “Completed” while entitlements persist in target systems.

## 5. Decision Outcomes to Distinguish

No single enum fits every IGA product. A practical taxonomy includes:

| Decision | Interpretation | Follow-Up Required |
|---|---|---|
| **RETAIN / CERTIFY** | Current access remains valid in reviewed scope | Record rationale, version, next review cycle |
| **REVOKE** | Access is no longer permitted | Generate removal task, track readback |
| **MODIFY** | Partial access needed; scope/duration must shrink | Compute new desired entitlement and execute change |
| **NEED_MORE_INFO** | Insufficient data to conclude | Request details; never auto-certify |
| **ESCALATE** | Reviewer lacks authority or spots risk | Route to valid owner/security |
| **EXCEPTION_REQUESTED** | Requires out-of-policy exception | Route through time-bound risk acceptance |
| **NOT_APPLICABLE / WRONG_OWNER** | Mis-routed or mis-mapped item | Reassign/fix mapping and re-review |
| **ABSTAIN** | Recipient declines due to conflict of interest | Route to independent reviewer |
| **OVERDUE / NO_RESPONSE** | No timely decision | Escalate or apply approved policy rules |

### Misconceptions to Avoid

- **NEED_MORE_INFO is not RETAIN.**
- **ESCALATE is not APPROVE.**
- **REVOKE does not prove access vanished.**
- **MODIFY never grants broader access without proper approval.**
- **OVERDUE never auto-becomes CERTIFIED** unless explicit policy dictates; even where policy specifies default revocation, weigh business impact, exceptions, and risk controls.
- **EXCEPTION_REQUESTED does not mean an exception is approved.**

## 6. Who Is the Reviewer and Do They Hold Authority?

Common reviewers:

| Reviewer | Suitable When | Limitations |
|---|---|---|
| **Line manager** | Confirming job duties and role | May lack data/resource specifics |
| **Resource/Data owner** | Reviewing access to datasets, projects, apps | Decides only within owned scope |
| **Application owner** | Verifying technical roles/entitlements | Does not replace Security SoD checks |
| **Security/PAM owner** | Privileges, toxic combinations, exceptions | Cannot invent business need for owners |
| **Project sponsor** | Sponsored contractors/partners | Sponsorship must remain valid |
| **Service/workload owner** | Bots, service principals, pipelines | Requires live registry and ownership |
| **Delegated reviewer** | Temporary delegate within scope/time | Cannot exceed delegator’s authority |
| **Policy-based reviewer** | Auto-certifying approved low-risk baselines | Requires policy version, tests, and evidence |

Assign a reviewer only when:

1. **Reviewer identity is active** and authenticated at required assurance.
2. Holds **authority over the exact target/resource/tenant**.
3. No policy-prohibited **self-review or conflict of interest**.
4. Not a Leaver or acting on an expired delegation.
5. Provided adequate **access explanation** to decide.
6. An escalation path exists if they cannot conclude.

**Prohibiting self-review does not mean managers can never review team members’ access**; organizations define independence boundaries by risk and SoD.

## 7. Evidence Reviewers Must See

A screen showing only `ADMIN_APP_07` without describing what it does turns review into a formality.

Provide at minimum:

- Beneficiary’s canonical identity and **Joiner–Mover–Leaver** status.
- Current role/job function/department from HRIS/contracts.
- **Business name** of the entitlement plus actual technical permission.
- **Permitted actions**, e.g., `report.read`, `report.export`, `payment.approve`.
- **Scope:** tenant, environment, project, data, and resources.
- **Grant source/provenance:** baseline role, approved request, direct grant, or exception.
- **Grant date, granter, approval, and expiration.**
- Usage metadata when reliably collected and meaningful.
- Risk tier, SoD conflicts, data sensitivity, inherited rights.
- Related rights altering effective permissions.
- Last readback timestamp, freshness, and target coverage.

### Missing Usage Neither Proves Right Nor Wrong

Zero usage over 90 days is an investigative cue, yet **does not prove access is unneeded**: on-call or emergency rights stay quiet until needed. Conversely, frequent use **does not prove access is permitted** if the user transferred departments or violates SoD.

**Usage is one piece of evidence, never the sole policy source.**

## 8. Direct Grants vs. Effective Permissions

Someone can inherit one permission from multiple sources:

~~~text
User Lan
  |-- Business role: FINANCE_ANALYST
  |      |-- Group: finance-read
  |      +-- Permission: report.read
  |
  |-- Direct grant: report.export (temporary, expired?)
  |
  +-- Nested group: project-alpha
         +-- Group: analytics-export
                +-- Permission: report.export
~~~

If the reviewer **REVOKES direct grant `report.export`** while the nested group still grants **`report.export`**, the user **has not lost export access**.

### Grant Paths to Inspect

| Grant Path | What to Check |
|---|---|
| **Direct role** | Active assignment and scope |
| **Role hierarchy** | Permissions inherited from parent/child roles |
| **Nested groups** | Multi-hop membership, cycles/target quirks |
| **Direct permission** | Out-of-catalog assignments |
| **SCIM Group mapping** | Target membership and entitlement mapping rules |
| **Local account grants** | Rights outside IdP/IGA |
| **Cloud IAM policy** | Resource conditions, role bindings, service principals |
| **Delegation/ReBAC** | Inherited owner/member/reviewer relationships |
| **JIT/PAM** | Eligible roles vs. Active grants, open sessions |
| **Tokens/sessions** | Stale claims, local sessions, standalone credentials |

**Review decisions must pinpoint which sources need modification** while defining **desired effective access**. Never delete a role in one spot and assume the resource now denies the action.

## 9. Review Scope and Differences Among Account, Role, Entitlement, and Permission

Campaign scopes vary:

| Review Type | Primary Object | Question |
|---|---|---|
| **Account review** | One account in an app | Does this account still have an owner and valid basis? |
| **Role assignment review** | User ↔ Role | Does the role still match current duties? |
| **Entitlement review** | User ↔ App permission/group | Is this entitlement still needed and valid? |
| **Privileged access review** | Admin, PAM/PIM/JIT | Are privileges still needed, narrow, and time-bound? |
| **Resource owner review** | Holders of access to one resource | Who can view/edit/export this resource? |
| **SoD review** | Conflicting entitlement sets | Do toxic combinations or self-approvals exist? |
| **Non-human access review** | Service accounts/workloads/devices | Are owner, purpose, credentials, and scope valid? |
| **External/guest review** | Contractors/partners | Are contracts/sponsors and expiries active? |

An **account review** keeping an account does not certify every **role/entitlement inside it**. Likewise, a reviewer can keep read roles while revoking export rights on the same account.

### Avoid Deleting Accounts When Only an Entitlement Needs Removal

A **REVOKE** decision on an item must specify **which entitlement is removed**, rather than deleting the entire User unless the campaign explicitly evaluates account existence or JML requires termination.

## 10. Base Decisions on Desired State, Not Current State Alone

In IAM, separate:

- **Observed state:** Accounts, roles, groups, and permissions live on targets.
- **Desired state:** Rights permitted by JML, roles, approvals, SoD, resource scope, and active exceptions.
- **Review decision:** Human/policy conclusion confirming, adjusting, or rejecting the basis for desired state.

Example:

| Element | Observed | Current Policy | Right Decision |
|---|---|---|---|
| Lan has Sales Export | ACTIVE | Lan Moved to Finance | REVOKE |
| Lan has Finance Reader | ACTIVE | Finance duties, right scope | RETAIN |
| Lan has Finance Admin | ACTIVE | Needs read only | MODIFY/REVOKE admin |
| Backup bot has `object.read` | ACTIVE | Owner/app active | Justified RETAIN |
| Contractor has prod account | ACTIVE | Contract expired | REVOKE per policy |
| Ownerless local admin | ACTIVE | No valid basis | INVESTIGATE/ESCALATE, apply containment |

**Never treat existing access as sufficient proof to keep it.** Access reviews catch historical drift rather than rubber-stamping whatever an app currently allows.

## 11. Temporal Data: Snapshots, As-Of, and Versions

During a campaign, employees transfer, accounts disable, groups update, or new requests grant rights. Every item needs an **as-of snapshot**.

### Useful Timestamps

| Milestone | Meaning |
|---|---|
| **campaignAsOf** | Data freeze timestamp for the campaign |
| **observedAt** | When entitlements were read at targets |
| **sourceVersion** | JML event/source revision |
| **reviewedAt** | When the reviewer concluded |
| **decisionEffectiveAt** | When the decision takes effect, if applicable |
| **fulfillmentAt** | When the connector applied changes |
| **verifiedAt** | When reconciliation verified target state |
| **grantExpiresAt** | Independent expiry of temporary/JIT grants |
| **reviewDueAt** | Campaign decision deadline |

### Stale Decision Failure Example

- Day 01: Campaign snapshots Lan in **Sales** holding `SALES_EXPORT`.
- Day 02: HRIS emits **Mover** to Finance; IAM strips Sales rights.
- Day 03: Reviewer opens Day 01 snapshot and clicks **RETAIN Sales Export**.
- Day 04: “Apply review” job accidentally re-grants removed Sales group.

This is a **stale review decision**. Workflows must separate **decisions on old snapshots** from **latest authoritative state**, checking versions/fencing right before mutation. **Never use RETAIN as a command to re-grant access revoked by JML.**

## 12. When Should You Choose RETAIN / CERTIFY?

**RETAIN** certifies that the item’s access **retains valid justification** within the evaluated scope.

Verify:

1. Beneficiary holds a **valid employment/sponsor relationship**.
2. Job or workload genuinely requires the **action/resource scope**.
3. Role/entitlement satisfies **least privilege**.
4. Grant provenance carries active approval/baseline policy.
5. No **Separation of Duties (SoD)** violations.
6. Compliant with data, tenant, environment, and time-window rules.
7. For privileged access, MFA/JIT/PAM, owner, and monitoring requirements met.
8. Reviewer holds authority and records a clear **reason code/rationale**.
9. Retention does not reactivate an expired grant.
10. Next review cycle and expiration follow risk tier.

### RETAIN Never Extends Indefinitely

If a **JIT grant expires in 30 minutes**, clicking RETAIN on eligibility or business need does not extend the live grant. If access carries a **contract expiry**, review cannot extend past the contract end date.

### Never Certify Because “They’ve Always Had It”

Years of uncomplained access is not proof of necessity. Base decisions on **current purpose and authority**.

## 13. When Should You Choose REVOKE?

REVOKE applies when access lacks justification, e.g.:

- Subject became a **Leaver** or contract ended.
- Subject **Moved** to another function.
- Mis-granted or cross-tenant out-of-scope access.
- Entitlement has an **unverified owner** and lacks proven need within deadline.
- Privileged right no longer needed or a narrower option exists.
- Access exceeds classification, limits, or SoD.
- Temporary grant or delegation expired.
- Duplicate/accidental grant lacking separate valid basis.

### Revoke Must Target the Exact Object

If a group holds **many valid members**, remove only Lan’s membership rather than deleting the group. If access comes from a business role, identify **which role assignment** to remove without cutting access tied to another active engagement.

### REVOKE Is Not Proof of Removal

An item with `decision=REVOKE` and `remediationState=OPEN` is incomplete. You must:

1. Identify the grant paths to remove.
2. Execute revocation via connector/API/PAM.
3. Read back the entitlement and equivalent paths.
4. Test that the action is denied when policy requires.
5. Address related sessions/tokens/local credentials.
6. Log evidence or open findings if residual access persists.

## 14. When Should You Choose MODIFY?

**MODIFY** fits when partial access remains needed yet must be **narrowed or adjusted**.

Examples:

| Current | Desired Post-Review | Task |
|---|---|---|
| Enterprise-wide `report.export` | Finance-only `report.read` | Remove export, keep/set read |
| Cloud Owner on subscription | `logs.read` on resource group | Revoke Owner, grant narrow role |
| `project.editor` across 2 projects | `project.editor` on project A only | Remove project B membership/binding |
| Access lacking expiry | Access ending at contract end | Enforce expiration |
| DB superuser | Maintenance via PAM session | Replace standing privilege with JIT |
| Unlimited approval delegation | Delegation during specific leave | Bound time and resources |

### MODIFY Cannot Self-Authorize Privilege Expansion

Switching **reader → admin** is **granting new sensitive privilege**, not a “technical adjustment.” Route through proper **access request/approval workflows** rather than using review decisions as a shortcut.

### Transition Ordering

MODIFY typically involves two steps:

1. Confirm the **new desired entitlement** is valid and approved.
2. Revoke the old entitlement and verify **zero residual privilege**.

For disruptive edits, sequence grant/revoke by risk and continuity—yet **never allow an overlap window creating a policy-banned toxic combination**.

## 15. Needing More Information, Escalating, or Declining Certification

Not every item has sufficient context for an immediate binary choice.

### NEED_MORE_INFO

Use when missing:

- Description of which **actions** the permission grants.
- Resource owner or sponsor.
- Contract relationship status.
- Meaningful usage data.
- Business impact if revoked.
- SoD or entitlement mapping details.

Record **questions to answer, accountable owner, and deadline**. Never leave items stuck indefinitely in Pending.

### ESCALATE

Appropriate when:

- Role holds **root/Global Admin** exceeding manager authority.
- **SoD conflicts**, sensitive data access, or legal exceptions arise.
- Assigned reviewer is not the true owner.
- Signs of unauthorized provisioning/incidents appear.
- Two reviewers submit conflicting decisions.
- Tooling lacks visibility yet reports demand certification.

### WRONG_OWNER / ABSTAIN

Recipients lacking authority or facing conflicts of interest must **reassign** to valid owners—never pressure them into clicking RETAIN to “clear backlog.”

**No response must never be implicitly interpreted as approval.** Define overdue, auto-revoke, or escalation policies upfront, especially for sensitive or outage-prone systems.

## 16. Conditional Decisions and Access Exceptions

Occasionally access must stay briefly during remediation:

- Legacy apps lacking granular roles.
- Admin access needed during an approved migration.
- Emergency contractor support while contract renewal is processed.
- Handover data migration prior to account disablement.

An **EXCEPTION_REQUESTED** record needs:

| Field | Meaning |
|---|---|
| **ExceptionId** | Unique identifier |
| **Risk owner** | Authorized risk acceptor |
| **Reason** | Why standard policy cannot apply right now |
| **Affected subject/resource** | Exact exception scope |
| **Compensating controls** | MFA, PAM, session monitoring, IP bounds, JIT |
| **Valid until** | Hard expiration, never indefinite |
| **Review trigger** | Re-evaluation date or JML event |
| **Remediation plan** | Path back to least privilege |
| **Approval evidence** | Approver and governing exception policy |

**Reviewers cannot self-issue exceptions by typing “OK for now” in comments.** Where policy requires Security/risk-owner sign-off, route properly before retaining access.

### Never Legalize Severe Unauthorized Access

For ended Leavers or unacceptable risks, **never use exceptions merely to close a campaign**. Terminate access per policy and arrange handovers through valid accounts and owners.

## 17. Reviewer Authority, Self-Review, and Separation of Duties

**Segregation/Separation of Duties (SoD)** mandates independence between conflicting functions.

### Self-Review Risks

- Admins certifying their own admin access.
- Direct-grant creators certifying their own grants where independent review is required.
- Holders of `payment.create` and `payment.approve` certifying both.
- Subordinate reviewers agreeing to Keep access for a manager without valid authority.

### Controls

1. **Verify reviewer identity** via IdP/IGA; never trust client-submitted fields.
2. **Block self-certification** where prohibited by policy.
3. **Mandate independent approvers** for privileges/root/break-glass.
4. Evaluate **effective permissions**, not just role names.
5. Resolve **role hierarchies, nested groups, and direct grants**.
6. Govern review delegations with **scope and expiry**.
7. Audit both **original assignee** and final actor.
8. Route severe SoD conflicts to independent security/risk owners.

**Having permission to edit one’s own assignments does not grant authority to self-certify their validity.**

## 18. Review Decisions and Access Review Campaigns

A **campaign** organizes a review cycle: scope, reviewers, deadlines, evidence, and summary reports.

### Essential Campaign Metadata

- **CampaignId, name, scope, owner.**
- **Review type:** manager, resource-owner, privileged, contractor, workload.
- **As-of date** and snapshot rules.
- **Population:** in-scope identities/accounts/entitlements.
- **Risk-based priority** and critical systems.
- **Reviewer assignment routing** and delegation.
- **Deadlines, reminders, escalations, overdue policies.**
- **Allowed decision types** and justification rules.
- **Remediation owners / SLAs.**
- **Closure criteria and reconciliation coverage.**

### Item-by-Item vs. Bundled Review

UIs may group entitlements for usability, yet **decisions must remain traceable to each certified item**. Bulk certification must never let reviewers accidentally approve an admin right hidden among hundreds of reader items.

### Campaign Closure

A campaign may close **decision collection** once decisions arrive, yet **remediation closure** finishes only when Revoke/Modify actions execute or approved exceptions are documented. Reports must separate both milestones.

## 19. Review Decisions in Joiner Lifecycle

**Joiner** focuses on initial provisioning; review decisions validate **post-onboarding checks** or early sensitive-access sweeps.

### Questions to Ask

- Is the account tied to a **properly proofed/enrolled identity**?
- Do birthright roles match **job function/relationship**?
- Do out-of-baseline access requests hold valid approvals and scopes?
- Did the hire receive a **cloned predecessor role** carrying excess access?
- Are pre-staged accounts **active before `effectiveAt`**?
- Did SCIM provisioning spawn a **default local admin**?
- Are JIT rights **eligible** only, rather than permanently enabled?
- Can owners explain every high-risk entitlement?

**RETAINing a birthright role** may be valid, yet never assume everything created at Joiner is birthright. **Out-of-duty rights must follow least privilege.**

### Example

Lan joins Sales. A 30-day review catches `SALES_READER` and `SALES_EXPORT_ADMIN`. The manager confirms read-only need: **RETAIN `SALES_READER`**, **REVOKE `SALES_EXPORT_ADMIN`**; target readback and export probes prove export is blocked.

## 20. Review Decisions in Mover Lifecycle

**Mover** shifts departments, roles, managers, projects, tenants, or worker types—posing high **privilege accumulation** risk when new rights add without stripping old ones.

### Example Table

| Review Item | Pre-Mover | Desired Post-Mover | Decision |
|---|---|---|---|
| CRM `SALES_READER` | Yes | No | REVOKE |
| CRM `CUSTOMER_EXPORT` | Yes | No | REVOKE, high priority |
| Finance `REPORT_READER` | No | Yes | New request/role assignment |
| Finance `INVOICE_APPROVER` | No | Conditional | Separate SoD and approval review |
| Project Alpha editor | Yes | Depends on involvement | RETAIN or REVOKE per new duties |

### Inspect Both Additions and Removals

A Mover transition finishes when **desired effective permissions** match new observed state. Certifying Finance Reader while overlooking Sales Export leaves residual access.

### Late Events

If a snapshot predated a Mover, never use **RETAIN** on that snapshot to restore rights already stripped by JML. Apply versioning/fencing, re-evaluate, or mark **SUPERSEDED** on material shifts.

## 21. Review Decisions in Leaver Lifecycle

**Leaver is an access-cutoff event**—never wait for a review campaign to close before deprovisioning when policy mandates cutoff at `effectiveAt`.

### Relationship to Review Decisions

- System proactively **disables accounts** or revokes rights per JML.
- Pending items for ended relationships must be **invalidated/re-evaluated**, never auto-CERTIFIED.
- Pre-Leaver **RETAIN** decisions never override newer Leaver events.
- Review **REVOKE** decisions support auditing, yet are **not the sole trigger to cut access**.
- Reconcile **SCIM groups, local accounts, PAM grants, cloud roles, API keys, tokens/sessions**, and direct grants.
- Residual findings require owners, deadlines, and containment.

### Multiple Concurrent Relationships

One person can hold two valid engagements. When one ends, identify **which entitlements stem from that engagement**. Never blindly wipe every account by email or keep everything simply because one engagement survives when **specific rights belong to the ended one**.

### Rejoiner

When a former worker returns, **prior RETAIN decisions never auto-restore**. Compute eligibility and entitlements fresh against new roles/relationships, current proofing/enrollment, and valid approvals.

## 22. Privileged Access Review: Admin, PAM, PIM, and JIT

Privileged access can inflict wide harm even briefly.

| Object | Decision Focus |
|---|---|
| **Standing admin role** | Can it move to scoped JIT or must it stay always-on? |
| **PIM eligibility** | Should the subject stay eligible to activate privilege? |
| **Active JIT grant** | Still justified or revoke immediately? |
| **PAM privileged session** | Still tied to a valid incident and monitored? |
| **Break-glass account** | Owner, credential control, emergency readiness, post-use review? |
| **Cloud IAM role binding** | Scoped to exact project/subscription/tenant? |
| **Database admin access** | Exceeds specific SELECT/maintenance needs? |

### Do Not Confuse Eligibility with Active Grants

Reviewing `ELIGIBLE_ROLE=PROD_ADMIN` may REVOKE eligibility; even with zero Active grants today, handle previously issued grants and tokens per policy.

### Do Not Blindly Delete Break-Glass

Emergency accounts may sit idle for months while remaining **essential for crisis recovery**. Verify owners, risk, credential protections, drills/tests, and post-use reviews—never delete solely on **zero usage**.

## 23. Review Decisions for Service Accounts, Workloads, and Device Identities

**Non-human identities** lack HRIS managers. **Service accounts, bots, CI/CD pipelines, cloud service principals, workload identities, and device identities** require dedicated review models.

### Required Evidence

| Field | Example |
|---|---|
| **Workload ID** | `workload:reporting-batch` |
| **Owner team / sponsor** | Analytics Platform |
| **Business purpose** | Nightly financial report generation |
| **System/resource** | Storage `reports-prod`, queue `notifications` |
| **Permissions** | `object.read`, `message.publish` |
| **Credential type** | Workload federation, managed identity, certificate |
| **Environment/tenant** | Production, tenant `org-vn` |
| **Last use / execution proof** | Job runs and API audits within valid window |
| **Review/expiry** | Next review date, decommission date |
| **Dependencies** | Production jobs or downstream services relying on it |

### Appropriate Decisions

- **RETAIN** when workload is active, owner valid, privileges minimal, credentials protected.
- **MODIFY** to downgrade cloud roles or migrate shared secrets to workload federation.
- **REVOKE** when workload is retired or permissions exceed purpose.
- **ESCALATE** when ownerless or production impact of a critical account is unclear.
- **EXCEPTION** time-bound if legacy apps lack safer authentication.

**Human owner departure never means auto-deleting the workload.** Transfer ownership, inspect secrets the departed person might know, and review rights against the workload lifecycle.

## 24. Review Decisions for Contractors, Partners, and Guests

External accounts derive lifecycles from **contracts, sponsors, and partner registries**, often outside employee HRIS.

### What Reviewers Must Verify

- Is the **sponsor** active and authorized?
- Is the contract/engagement active?
- Does the guest account belong to the right partner/tenant?
- Are rights bounded to contracted projects, datasets, and dates?
- Does **MFA/federation trust** meet policy?
- Have actions/permissions exceeded the contract or touched sensitive data?
- Are there standalone sessions/API keys/local credentials?
- When a sponsor leaves, do guest reviews route to a new owner?
- On contract end, does IAM auto-revoke rather than waiting for quarterly campaigns?

### Never Lump All “Guests” Under One Policy

A production engineering contractor and a read-only document partner may both be guests, yet **must not share identical review and retention policies**. Base decisions on **risk, resource scope, and relationship**.

## 25. SoD and Toxic Combinations in Review Decisions

**Separation of Duties (SoD)** bars holding or executing conflicting rights simultaneously.

Example:

~~~text
Permission A: vendor.create
Permission B: vendor.payment.approve

Policy:
  No subject may hold both A and B
  for the same financial control scope
  unless explicitly permitted by a documented control design.
~~~

**This rule is an illustrative business example**, not a universal mandate.

### Risks to Catch

1. Conflicting permissions hidden inside **differently named roles**.
2. Role hierarchies inheriting unseen permissions.
3. One right from a **nested group** combined with a direct grant.
4. User holding both `requestAccess` and `approveOwnAccess`.
5. Conflicts scoped to **a specific resource** rather than whole apps.
6. Temporary JIT grants combining with standing roles to violate SoD.
7. Reviewers self-certifying their own rights.

### Resolution

- Compute scoped **effective permission sets**.
- Inspect provenance and age of each grant.
- Prioritize **revoking/adjusting** obsolete rights.
- If using **compensating controls**, obtain independent exception approval, expiry, owner, and audit.
- Never click **RETAIN** on both roles merely because two separate managers approved them.

## 26. Decisions and Remediation: Two Independent State Machines

Design example:

~~~mermaid
stateDiagram-v2
    [*] --> PendingReview
    PendingReview --> NeedInfo: Missing evidence
    NeedInfo --> PendingReview: New details added
    PendingReview --> Retained: Justified certification
    PendingReview --> RevokeDecided: Removal requested
    PendingReview --> ModifyDecided: Scope adjustment requested
    PendingReview --> Escalated: Reviewer lacks authority
    Escalated --> PendingReview: Valid reviewer handles
    RevokeDecided --> Remediating: Dispatch revoke
    ModifyDecided --> Remediating: Dispatch update
    Remediating --> Verified: Target readback matches
    Remediating --> Partial: Residual access or failure
    Partial --> Remediating: Controlled remediation retry
    Retained --> Closed: Valid decision, no new conflict
    Verified --> Closed
    Closed --> [*]
~~~

This is a **reference workflow**. Production systems add states for denies, cancellations, exceptions, campaign closes, and expirations. Crucially, **unverified remediation never closes the item’s real access risk**.

### Prevent Last-Writer-Wins

Never let a late RETAIN decision overwrite a REVOKE triggered by Leaver/incident or newer `sourceVersion`. Enforce **event ordering, version checks, and conditional commits**.

## 27. From REVOKE/MODIFY to SCIM and Target Systems

Decisions must reach wherever the permissions actually live.

### SCIM 2.0 Example

- IAM/IGA resolves **target User ID** and **Group ID** via trusted mapping.
- If access stems from membership, the connector **removes the User from `Group.members`**.
- For full account/Leaver decisions, connectors may **deactivate Users** per policy and provider capability.
- For SaaS-specific APIs, invoke dedicated connectors.
- Read back **User/Group/entitlements** afterward to verify state.

**SCIM `User.groups` in core schema is read-only.** Never rely on patching `User.groups` directly as the standard way to drop memberships. Use `Group.members` or provider-supported APIs.

### Example `PATCH /Groups/{groupId}` to Remove Membership

~~~http
PATCH /scim/v2/Groups/group-finance-reader HTTP/1.1
Host: app.example.org
Authorization: Bearer <REDACTED_CONNECTOR_TOKEN>
Content-Type: application/scim+json
~~~

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"app-user-7839\"]"
    }
  ]
}
~~~

This relies on SCIM PATCH valuePath filtering; verify whether the service provider supports **PATCH, valuePath filtering, and this behavior**. `/scim/v2` is an illustrative prefix, not mandatory across all products.

### Never Infer Everything from HTTP 200

HTTP 200/204 shows protocol acceptance, yet effective access may persist via another role or standalone session/token. High-risk decisions need **entitlement readback and action verification**.

## 28. IdP, SSO, OAuth, and Stale Tokens Post-Review Decision

Access reviews may update IdP/IGA entitlements while users still hold:

- **SSO sessions** at the IdP or relying parties.
- **SAML assertions/app-local sessions** already established.
- Unexpired **OAuth access tokens**.
- Unrevoked **refresh tokens**.
- **API keys, PATs, SSH keys, certificates** in target apps.
- **Role/permission caches** inside resource servers.

### Example

Review **REVOKES `FINANCE_EXPORT`** at 10:00. SCIM drops the group at 10:01, yet the API accepts a JWT issued at 09:55 carrying export claims (`exp=11:00`). If the API trusts stale claims without checking **live authorization**, exports continue until expiry.

**Revocation strategy must match risk and platform capability**: cache invalidation, live permission checks, token introspection/revocation, tuned TTLs, gateway/RS blocking, or local session termination.

### Never Confuse ID Tokens with Access Tokens

**OIDC ID tokens** attest authentication to clients, never authorizing backend API calls. **OAuth access tokens** target resource servers and still require audience/scope/object authorization; scopes alone never replace RBAC/ABAC.

## 29. Concurrency, Retries, and Idempotency of Review Decisions

IGA engines run queues, batches, webhooks, retries, and timeouts. Guard against stale decisions resurrecting access.

### Failure/Concurrency Scenarios

| Scenario | Risk | Proper Handling |
|---|---|---|
| **Reviewer double-clicks** | Duplicate grant/revoke tasks | Deduplicate by `reviewItemId` + `decisionVersion` |
| **Connector timeout** | Unclear if revoke applied | Read back before retrying |
| **HTTP 429/5xx** | Transient failure | Bounded backoff and escalation |
| **Post-snapshot Leaver** | RETAIN re-grants terminated role | Check JML `sourceVersion`/fencing |
| **Mid-review Mover** | Rationale/role invalid | Re-evaluate or supersede |
| **Two reviewers disagree** | Arbitrary last-writer-wins | Explicit combining/quorum rules |
| **Target account ID changes** | Wrong account revoked | Re-verify identity-to-target mapping |
| **Deleted Group** | HTTP 404 | Compare desired/observed; avoid infinite retry |
| **Multi-source permission** | Removing one grant leaves effective access | Compute effective rights; remove invalid paths |
| **Remediation rollback** | Restores Leaver access | Never roll back over newer JML state |

### Pseudocode Guarding Against Stale Decisions

~~~text
function applyReviewDecision(reviewItemId, decisionVersion):
    item = loadReviewItem(reviewItemId)
    decision = loadDecision(reviewItemId, decisionVersion)

    if decision.itemVersion != item.snapshotVersion:
        return STALE_DECISION

    identity = loadCurrentAuthoritativeIdentity(item.subjectId)
    relationship = loadCurrentRelationship(item.relationshipId)
    target = resolveVerifiedTargetAccount(item.targetAccountId)

    desired = calculateCurrentDesiredAccess(
        identity, relationship, item.entitlement, item.scope, policies
    )

    if identity.isLeaverOrDisabledFor(item.relationshipId):
        desired.mustNotRetainObsoleteAccess = true

    if newerJmlEventSupersedes(decision.sourceVersion):
        return REEVALUATE_BEFORE_ACTION

    if decision.type == RETAIN:
        if not currentPolicySupportsRetention(item, desired):
            return REEVALUATE
        recordAttestationWithoutRegrantingOldAccess()
        return CERTIFIED

    if decision.type in [REVOKE, MODIFY]:
        plan = calculateMinimalTargetChanges(decision, desired, target)
        enforceNoUnexpectedPrivilegeEscalation(plan)
        applyChangesWithIdempotentOperations(plan)
        observed = readBackTargetEffectiveAccess(target)
        if not observedMatchesDesired(observed, desired):
            createRemediationFindingWithOwnerAndDeadline()
            return PARTIAL
        return VERIFIED

    return WAIT_FOR_AUTHORIZED_RESOLUTION
~~~

This is **pseudocode**, not production code; real implementations must guard commit-time races, concurrent relationships, target objects, and every grant path.

### Key Invariant

**RETAIN is an attestation decision, never an automatic grant command.** This stops stale reviews from resurrecting revoked rights.

## 30. What Audit Data Must a Review Decision Store?

Audit records must answer:

> Who certified or rejected whose access, on which resource, viewing what data, when, and under which policy; and if removal/adjustment was required, how was it executed and verified?

### Sample Review Decision

~~~json
{
  "decisionId": "review-dec-20261123-042",
  "campaignId": "quarterly-critical-access-2026q4",
  "reviewItemId": "item-crm-export-2046",
  "reviewItemVersion": 5,
  "subjectId": "person-2046",
  "relationshipId": "employment-2046-v1",
  "targetSystem": "crm-production",
  "targetAccountId": "crm-user-7839",
  "entitlementId": "crm-customer-export",
  "resourceScope": {"tenantId": "org-vn", "region": "north"},
  "observedAt": "2026-11-23T08:30:00+07:00",
  "reviewerId": "manager-7812",
  "decision": "REVOKE",
  "reasonCode": "ROLE_CHANGED_NO_LONGER_REQUIRED",
  "reviewedAt": "2026-11-23T09:20:00+07:00",
  "policyVersion": "access-review-v6",
  "remediationState": "PENDING",
  "correlationId": "review-corr-a013"
}
~~~

This is an **illustrative internal schema**, not an IGA or SCIM mandate.

### Audit Layers to Separate

- **Review decision:** RETAIN/REVOKE/MODIFY with reason and reviewer authority.
- **Remediation operation:** Exact commands sent, target, operation ID, protocol outcome.
- **Observed result:** Post-action readback, timestamp, coverage.
- **Runtime evidence:** Whether actions/permissions remain allowed where probed.
- **Exceptions/remediation findings:** Gaps, owners, SLAs, compensating controls.

**Never log passwords, access tokens, refresh tokens, API keys, private keys, or excessive HR records.** Protect audit logs from tampering and restrict read access and retention per policy.

## 31. Managing Sensitive Data and Privacy in Access Reviews

Campaigns surface sensitive personal facts: managers, departments, roles, sign-in histories, app usage, and data scopes.

### Principles

1. **Data minimization:** Display only facts required for decisions.
2. **Need-to-know:** Managers view only items within their authority.
3. **Tenant isolation:** Tenant A reviewers must never view tenant B data.
4. **Pseudonymization where suitable:** Use stable IDs and needed metadata instead of exporting full PII.
5. **Protected decision logs:** Block users from altering past decisions or `actorId`.
6. **Usage privacy:** Access frequency informs governance, not arbitrary personal performance scoring.
7. **Retention:** Retain evidence per policy/law—not forever “just in case.”
8. **Reviewer lifecycle:** Strip campaign access when reviewers Mover/Leaver or delegations expire.

**Viewing review data is itself an entitlement**, requiring standard access controls.

## 32. Common Pitfalls in Review Decisions

| Mistake | Consequence | Prevention |
|---|---|---|
| **Unconditional bulk approve** | Retains bloated access en masse | Surface risk, throttle bulk actions, require reasons |
| **Not understanding role names** | Blindly certifies admin privileges | Catalog explaining real actions/effective rights |
| **Checking only IdP groups** | Misses local/direct grants | Target inventory and reconciliation |
| **RETAIN due to zero usage** | Lacks valid justification or misreads telemetry | Verify duties, risk, ownership |
| **RETAIN due to heavy usage** | Rubber-stamps out-of-policy rights | Enforce desired state, SoD, and scope |
| **Admin self-certification** | Conflict of interest | Independent review per SoD |
| **Missing `sourceVersion`** | Re-opens rights post-Mover/Leaver | Snapshots/versions/fencing |
| **Conflating eligible vs. active** | Misses PAM JIT risk | Review both eligibility and active grants |
| **Removing only direct roles** | Nested groups preserve access | Evaluate effective rights and all grant sources |
| **REVOKE = Completed immediately** | Access survives on targets | Remediation + readback |
| **Ignoring stale tokens** | Old sessions keep working | Token/session/cache controls |
| **Silence = certified** | Unreviewed excess persists | Explicit escalation/default policy |
| **Deleting all orphan accounts** | Breaks valid services/break-glass | Verify owners and risk before acting |
| **Wrong-tenant review** | Mutates wrong subject | Immutable IDs and tenant guards |
| **Unapproved Modify expansion** | Privilege escalation bypass | Route expansions through new request approvals |
| **Closing campaigns while Partial** | False compliance reports | Separate review closure and remediation closure |
| **Ownerless findings** | Drift lingers indefinitely | Tickets, SLAs, escalations |
| **Departed reviewers still approving** | Unauthorized certifications | Check reviewer authority at decision time |

## 33. Metrics for Evaluating Review Decisions and Remediation

| Metric | Usage | Watch Out |
|---|---|---|
| **Review completion rate** | Share of items with valid decisions | Does not measure decision quality alone |
| **Retain/Revoke/Modify split** | Outcome distribution by system/risk | Low Revoke rate does not guarantee safety |
| **Bulk-certification rate** | Tracks mass clicking | Watch sensitive items closely |
| **Reviewer reassignment rate** | Exposes weak owner mappings | Measure routing accuracy too |
| **Overdue aging** | Overdue items by risk | Escalate; never auto-approve |
| **High-risk entitlement coverage** | Share of admin/export/secret roles reviewed | Include out-of-IdP effective grants |
| **Review evidence freshness** | Age of target/JML data | Cut stale-snapshot decisions |
| **SoD conflicts found** | Conflicting rights needing resolution | Bounded by collection coverage |
| **Revocation verified rate** | Share of REVOKEs verified via readback | Separate HTTP ack from observed state |
| **Modification verified rate** | Share of MODIFYs matching new scope/role | Check both excess and missing access |
| **Decision-to-revoke latency** | Time from decision to effective denial | Crucial for high-risk access |
| **Leaver residual access** | Access surviving past `effectiveAt` | Never wait for next campaign |
| **Unowned grant findings** | Grants lacking owners or approvals | Investigate before blind deletion |
| **Reconciliation coverage** | Share of targets readable/reconcilable | Disclose blind spots |
| **Policy exception aging** | Exceptions open past expiry | Prevent eternal exceptions |
| **Reviewer decision consistency** | Divergence across peers on similar cases | Do not force uniform RETAIN |

### Never Optimize KPIs in Ways That Subvert Security

Setting “100% review done by Friday” without tracking **actual excess removal** drives rubber-stamping. Pair metrics with **risk reduction, remediation, evidence quality, and effective access**.

## 34. Testing Decisions and Workflows

Access review systems must test **data, authority, decisions, and remediation**.

| Test Case | Scenario | Expected Result |
|---|---|---|
| **Valid Retain** | Right owner, ACTIVE user, valid access | RETAIN with evidence |
| **Leaver** | Subject TERMINATED | Stale RETAIN blocked against policy |
| **Mover** | Sales → Finance | Sales export REVOKED; never re-granted |
| **Unauthorized reviewer** | Out-of-scope user clicks Certify | Action rejected |
| **Prohibited self-review** | User certifies own admin role | Reassigned/denied |
| **Stale snapshot** | JML event newer than review item | Re-evaluated/superseded |
| **Nested group** | Direct grant removed, nested grant remains | Not marked VERIFIED |
| **Dual grant sources** | Role A and Group B grant same action | Recompute effective access |
| **No response** | Reviewer misses deadline | Overdue/escalation policy runs; no auto-certify |
| **Ownerless role** | Cannot verify business purpose | Need info/escalate |
| **Modify widens access** | Reader → Admin | Requires elevation approval |
| **Expired JIT** | Reviewer Retains stale item | Does not reactivate Active grant |
| **Token keeps old role** | SCIM removes group | Resource server denies per revocation policy |
| **Connector timeout** | Target revoked yet response dropped | Readback before retry |
| **Partial revoke** | Some targets still hold access | Open finding and continue remediation |
| **Cross-tenant** | Tenant A reviewer acts on tenant B item | Denied |
| **Multiple relationships** | One ends, another remains active | Retain only access backed by active basis |
| **Service owner Leaver** | Workload still active | Transfer owner and review; no blind deletion |
| **Unused break-glass** | Zero routine usage | Review controls and readiness; no auto-delete |
| **Expired compensating control** | Exception exceeds expiry | Escalate/revoke per policy |

### Recommended Test Suites

1. **Policy unit tests:** Retain/Revoke/Modify, SoD, reviewer authority.
2. **Data quality tests:** Missing owners, duplicate IDs, wrong tenants, unknown grant sources.
3. **Workflow tests:** Reassignment, overdue, versioning, conflicts, multi-reviewer.
4. **JML regression tests:** Joiner, Mover, Leaver, Rejoiner, stale approvals.
5. **Integration tests:** SCIM, IdP, PAM, app APIs, cloud IAM.
6. **Concurrency tests:** Decisions racing with revocation or provisioning.
7. **Failure injection:** Timeouts, 429, 5xx, partial updates, unavailable PDP.
8. **Runtime tests:** Revoked permissions genuinely fail authorization.
9. **Audit tests:** End-to-end decision–operation–readback links without secret leaks.

## 35. Runbook: When a Review Decision Cannot Finish

### A. Reviewer Does Not Understand the Entitlement

1. Identify entitlement ID, target system, tenant, and real actions.
2. Inspect catalog descriptions and role/group/permission mappings.
3. Check effective permissions across hierarchies and direct grants.
4. Contact the authorized resource/application owner.
5. Use **NEED_MORE_INFO** or **ESCALATE**—never blindly click RETAIN.
6. Log catalog gaps to improve future campaigns.

### B. Reviewer Lost Authority

1. Check reviewer identity, lifecycle, delegation, and owner assignment.
2. Resolve live resource owner/team.
3. Reassign to the valid person or policy review authority.
4. Invalidate any unauthorized decision.
5. Log reassignment event and notify new deadline.
6. Never assign the access requester as substitute reviewer.

### C. Reviewer Selected REVOKE Yet User Retains Access

1. Identify **`decisionId`, `reviewItem`, target account, and entitlement**.
2. Check whether the connector reached the right system/tenant.
3. Read back roles/groups/direct permissions, including nested/hierarchical ones.
4. Inspect sessions, JWT/access tokens, refresh tokens, local accounts, and API keys.
5. Block high-risk actions at PEP/RS where feasible.
6. Open finding with owner, SLA, compensating controls, and evidence.
7. Close only when **effective access** matches desired state in verified scope.

### D. RETAIN Recorded After Leaver or Mover

1. Halt grant/re-grant jobs triggered by stale decisions.
2. Fetch live JML source with version/`effectiveAt`.
3. Identify which accounts/entitlements reopened.
4. Revoke/block out-of-policy rights.
5. Fix snapshot/version/fencing logic and test race conditions.
6. Open security/audit incident if unauthorized data access occurred.

### E. Revocation Caused a Service Disruption

1. Identify removed right, target, and workload/user dependencies.
2. Review rationale and check with business owner.
3. Determine whether **another valid grant** or approved scoped/JIT option applies.
4. Never blindly restore `global-admin` just to “get things working.”
5. Re-provision exact needed access with **fresh approval or valid policy** compliant with JML.
6. Add dependency mapping, owners, and tests before next cycle.

## 36. End-to-End Scenario: Review Decisions Across JML

Suppose **Lan** joins Sales, later transfers to Finance, and eventually leaves. The company uses **HRIS, IAM/IGA, IdP SSO/MFA, SCIM** for CRM, and an RBAC/ABAC Finance app.

### Phase 1 — Joiner

HRIS creates `identityId=person-2046` and an employment relationship with `effectiveAt`. IAM provisions IdP and CRM Sales Reader. Lan requests project export access with owner and separate approval. During post-onboarding review, the manager sees **`SALES_READER`** and **`CUSTOMER_EXPORT`**. The manager selects **RETAIN Reader** and asks Security to inspect export scope and duration.

### Phase 2 — Reviewing Export Access

Security sees export is needed only for one migration. Decision is **MODIFY** from standing export to **JIT export** on approved datasets over a short window. Connectors strip the broad role and configure a time-bound grant; target readback proves out-of-scope export is blocked.

### Phase 3 — Mover

Lan moves to Finance. HRIS emits Mover; IAM computes Finance Reader and revokes Sales permissions. Meanwhile, an active campaign using an older snapshot still lists **`SALES_READER`**. A reviewer clicks RETAIN on the stale item; the workflow sees a newer JML `sourceVersion` and **refuses to re-grant the Sales role**.

### Phase 4 — SoD Review

Lan is nominated for invoice approval. Before granting, IGA computes effective permissions to ensure Lan cannot both create and approve the same transaction. Authorized reviewers certify only if SoD holds, while runtime authorization still blocks `invoice.approve` on invoices Lan authored.

### Phase 5 — Leaver

Lan leaves effective immediately. IAM disables IdP and deprovisions via SCIM/APIs while handling sessions/tokens and local rights. A stale RETAIN from an old campaign cannot override Leaver. Security and app owners verify CRM denies `customer.export`, Finance denies `invoice.approve`, and API keys/direct grants are cleaned up.

### Phase 6 — Rejoiner

Lan returns in a different role. IAM links the historical identity per policy, yet validates the new relationship, rights, and scope. **Never reactivate prior RETAIN decisions, approvals, or JIT grants.** Post-onboarding review verifies entitlements match current duties.

### Scenario Conclusion

**Review decisions hold value only when bound to the right person, entitlement, data version, reviewer, and active work basis.** Revocations/modifications must be verified at targets—never stopping at the review record.

## 37. Checklist for Reliable Review Decisions

1. **Concepts:** Separated review decisions from access request approvals, authorization, and provisioning?
2. **Item scope:** Clear `subjectId`, target account, entitlement, action, and resource/tenant?
3. **Provenance:** Identified whether grants stem from business roles, groups, direct permissions, exceptions, or JIT?
4. **Effective permissions:** Evaluated nested groups, role hierarchies, dual grants, direct grants, and scope?
5. **JML:** Verified live identity/relationship, `effectiveAt`, and `sourceVersion`?
6. **Reviewer authority:** Reviewers scoped to resource/tenant without SoD-violating self-review?
7. **Evidence:** Reviewers see purpose, owner, approval, expiry, usage, and data freshness?
8. **Risk:** Classified admin, export, secret, cross-tenant, and SoD conflicts?
9. **Decision types:** Clearly separated RETAIN, REVOKE, MODIFY, NEED_MORE_INFO, ESCALATE, EXCEPTION?
10. **Retain:** Backed by job need without acting as infinite re-grant/renewal?
11. **Revoke:** Targets exact grant source/object without wiping unrelated accounts/groups?
12. **Modify:** Any privilege increase routed through proper access request approvals?
13. **Exceptions:** Carry risk owners, expiries, and controls without rubber-stamping dead access?
14. **Overdue:** No-response never treated automatically as Certified?
15. **Campaigns:** Stored snapshot as-of, `observedAt`, and review item versions?
16. **Stale decisions:** Newer Mover/Leaver blocks RETAIN/re-grant?
17. **SCIM/APIs:** Group/role removals verified against right tenant and target IDs?
18. **Tokens/sessions:** Accounted for JWTs, IdP/SP sessions, local accounts, and PATs?
19. **PAM/PIM:** Reviewed eligibility separately from Active grants and break-glass?
20. **Service/workload:** Non-human identities carry distinct owners/purposes and lifecycles?
21. **Contractors/guests:** Sponsors and contract expiries reflected in desired state?
22. **Security/privacy:** Reviewers see minimal needed data; audits protected and free of secrets?
23. **Idempotency:** Retries/timeouts/double clicks never re-grant against policy?
24. **Remediation:** REVOKE/MODIFY carry operations, owners, SLAs, and readback?
25. **Effective denial:** Target genuinely blocks revoked actions when policy demands?
26. **Metrics:** Track completion and verified revocation separately rather than clicks alone?
27. **SoD:** Reviews detect toxic permission combinations in effective access?
28. **Audit:** Captures `decisionId`, `reviewerId`, `reasonCode`, `policyVersion`, snapshot, and correlation?
29. **Coverage:** Discloses unobserved local, cloud, or legacy app rights?
30. **Closure:** Marks remediation complete only when desired matches observed or exceptions are properly governed?

### Key Takeaways

**A review decision is a justified determination on whether existing access should be retained, revoked, adjusted, or investigated further.** Sound decisions rely on **live identity and relationship state, business need, effective permissions, risk, SoD, scope, reviewer authority, and versioned/timestamped evidence**. **RETAIN is never a re-grant command; REVOKE never proves access is gone; MODIFY must never become a privilege-escalation shortcut.** Across **Joiner–Mover–Leaver**, decisions remain subordinate to newer JML events and execute via **IdP/SSO, SCIM, PAM, RBAC/ABAC, session/token controls, and reconciliation** so **unjustified access cannot linger as residual risk**.
