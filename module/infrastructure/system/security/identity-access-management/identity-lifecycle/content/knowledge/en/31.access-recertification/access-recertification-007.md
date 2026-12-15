# Alternate Reviewers in Access Recertification – Routing, Authority, and Auditing

## Learning Objectives

After this lesson, learners will be able to:

- Explain **alternate reviewers (substitute/alternate reviewers)** in **Access recertification** campaigns, distinguishing them from primary reviewers, delegates, permanent transfers, escalation handlers, and new-access approvers.
- List situations requiring reviewer replacement: leave, Mover, Leaver, manager/resource-owner change, orphan resources, SoD conflicts, expiries, and data errors.
- Design criteria for **authority, scope, independence, validity term, and transfer eligibility** before an alternate reviewer makes decisions.
- Model **review items, campaigns, reviewer assignments, reassignment events, delegated authority, decisions, remediation tasks, and audit evidence**.
- Build a **deny-by-default** state machine for routing, transferring reviewers, approving, revoking, and verifying effective access.
- Coordinate **HRIS, IdP/SSO, IGA, SCIM, RBAC/ABAC/PBAC, PAM, target applications, and reconciliation** across the **Joiner–Mover–Leaver** lifecycle.
- Prevent **self-review, rubber-stamping, under-qualified reviewers, stale-owner decisions, unauthorized proxy approvals, race conditions, and stale decisions**.
- Design SLAs/escalations, dashboards, negative tests, and realistic scenarios to reduce **residual access**.

## 1. What Is an Alternate Reviewer?

In **Access recertification**, a **reviewer** is someone authorized to evaluate an existing set of permissions and make a policy decision: whether the access **remains appropriate to keep, must be revoked, or requires further review**.

An **alternate reviewer** is a person or group **assigned in a controlled manner by the workflow** to assume part or all of the review responsibility when the originally intended reviewer **cannot, is no longer suited to, or is not permitted to decide**.

Example: a quarterly campaign requires direct managers to review employees' CRM access. Before the review deadline, a manager transfers to another department or leaves the company. Leaving the former manager as reviewer risks invalid authority on outcomes. The system must verify the **new manager** or route items to an **authorized owner/oversight group**, preserving complete history.

Within module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**, alternate reviewers ensure access reviews continue uninterrupted across **Joiner–Mover–Leaver** transitions while connecting **HRIS/identity registries, IdP/SSO, SCIM, RBAC/ABAC, service accounts, auditing, and residual-access removal**.

**Key point:** an alternate reviewer is not “just anyone allowed to click Approve to finish the campaign.” They must hold **authority over the exact review item, sufficient data to evaluate, no conflict of interest, active status, and a documented assignment trail**.

### 1.1. Why Are Alternate Reviewers Needed?

| Situation | Risk If Unhandled | Desired Action |
| --- | --- | --- |
| Manager on extended leave | Reviews stall until deadline | Time-bound delegation or authorized fallback |
| Reviewer Leaver | Identity disabled yet task remains assigned | Revoke assignment, transfer to new reviewer |
| Reviewer Mover | No longer manages the team or resource | Check new owner/manager, reassign |
| Application owner changes | Old reviewer lacks authority | Use current ownership registry |
| Subject under review is the reviewer | Self-assessing own permissions | Independent reviewer per SoD |
| Review item assigned to wrong owner | Access “retained” without valid basis | Transfer to right owner or mark unresolved |
| Missing owner | Nobody takes accountability | Escalate to ownership verification process |
| Campaign nearing expiry | Temptation to auto-approve to hit SLA | Remind, escalate, exception; never treat as APPROVED |

## 2. Distinguishing Commonly Confused Roles

| Role / Concept | Meaning | Control Note |
| --- | --- | --- |
| **Primary reviewer** | Party initially assigned the review item by policy | Can be manager, application owner, or data owner |
| **Substitute reviewer** | Person designated to review in place of primary for item/campaign | Must verify authority and SoD |
| **Delegated reviewer** | Person authorized by primary reviewer within valid bounds | Effective per delegation; does not expand authority |
| **Reassigned reviewer** | Recipient transferred the task by system/process owner | Must log cause and initiating actor |
| **Fallback reviewer** | Backup person/group defined by policy when primary cannot resolve | Not an automatic right of every IAM admin |
| **Escalation reviewer** | Authorized party handling overdue or high-risk items | May arbitrate/route rather than auto-retaining |
| **Certification owner** | Owner of campaign, criteria, deadlines, and evidence | Not automatically authorized to decide all access |
| **Access request approver** | Approver of requests for new access | Different from reviewers evaluating existing access |
| **Beneficiary / access holder** | Person or workload holding the entitlement under review | May supply context, not default self-certifier |

### 2.1. Alternate Reviewer vs. Initial Owner Approval

**Owner approval** answers “should this access be granted for a new request?” **Access recertification** answers “is this existing access still needed and policy-compliant?”

A valid grant approval at Joiner **does not guarantee** access stays valid after multiple Mover changes. Conversely, an alternate reviewer deciding **KEEP** during recertification does not grant new roles or bypass runtime blocks.

### 2.2. Changing Reviewer Does Not Mean Changing Resource Owner

Review execution may be **delegated** for a limited period, yet the **accountable owner** of the resource does not automatically become the delegate. Workflows should store **accountable owner, actual decision maker, and authorization source** separately.

## 3. RACI and Accountability Model

| Activity | Accountable | Responsible | Stakeholders |
| --- | --- | --- | --- |
| Define which access requires review | Access governance/campaign owner | IGA team | Resource owners, security |
| Verify beneficiary's manager | HRIS/identity owner | HRIS/IGA connector | New manager |
| Verify resource owner | Resource governance | Resource catalog/CMDB steward | Application/data owner |
| Propose alternate reviewer | Appropriate policy/owner | IGA workflow | Old reviewer, certification owner |
| Approve substitution when needed | Independent owner or authority per policy | Workflow | Security/SoD |
| Make recertification decision | Current authorized reviewer | Acting reviewer | Manager/resource owner, risk team |
| Execute post-decision revocation | System owner/IAM ops | Connector/target admin | IGA |
| Verify access changed | Access governance | Reconciliation/target | Auditor, resource owner |
| Check audits and exceptions | Compliance/security per scope | Auditor/IGA | Campaign owner |

This table is a **responsibility template**, not a mandatory RACI for every enterprise. Organizations may combine roles for standard privileges while keeping **appropriate independence for sensitive access**.

### 3.1. Who Approves Reviewer Changes?

Depending on policy, this can be:

- **Automated rules** from HRIS/ownership registry (new manager, new owner).
- **Current resource owner** or authorized owner group.
- **Certification campaign owner** authorized to swap reviewers within approved scope.
- **Security/IGA governance** when conflicts of interest, missing owners, or high privileges exist.

Never allow the **person under review to pick any coworker as their new reviewer** merely by editing a UI field.

## 4. When Is Reviewer Replacement Required?

### 4.1. Typical Causes

1. **Absence:** vacation, sick leave, temporary unavailability.
2. **Mover:** changing department, reporting line, job, or resource stewardship.
3. **Leaver:** reviewer's employment/engagement expired.
4. **Ownership change:** resource/application/data owner changed.
5. **Delegation expired/revoked:** review delegation lost validity.
6. **SoD conflict:** reviewer is the beneficiary or holds direct conflict of interest.
7. **Unresolved ownership:** no authorized person found in registry.
8. **Scope mismatch:** reviewer assigned privileges outside their tenant/project.
9. **Competence gap:** reviewer lacks context or role to assess specialized entitlements.
10. **Campaign policy change:** campaign updates routing/control rules.
11. **Deadline escalation:** task overdue and policy routes to an authorized reviewer.
12. **Account compromise:** reviewer account is security-blocked or suspected compromised.

Not every reason allows **auto-reassign**. For instance, short leave by a resource owner may permit temporary delegation, whereas missing ownership requires governance resolution first.

### 4.2. Cases That Must NOT Auto-Replace

- Original reviewer refused retention due to risk, and requester tries “finding an easier reviewer.”
- Reviewed subject attempts to choose their own reviewer.
- Owner registry conflicts, leaving accountability unclear.
- Privileged/cross-tenant access requiring independent security review where fallback lacks authority.
- One reviewer already selected DENY/REVOKE, yet someone asks to “re-evaluate” without a controlled appeal flow.
- System has not verified whether the substitute is ACTIVE or security-blocked.

**Changing reviewers must never become approval shopping**—repeatedly cycling evaluators until someone clicks KEEP.

## 5. Resolving Primary and Alternate Reviewers from Authoritative Sources

Reviewers may come from **manager hierarchies**, **resource ownership registries**, **application ownership**, **data classification**, **privileged access ownership**, or **workload ownership**.

| Recertification Type | Typical Primary Reviewer | Appropriate Fallback When Policy Permits |
| --- | --- | --- |
| Duty-based app access | Current line manager | Skip-level manager or authorized delegate |
| Sensitive data access | Data/resource owner | Scoped delegate or new accountable owner |
| Cloud IAM / admin roles | Privileged resource owner + security | Independent PAM/IGA reviewer |
| App local roles | Application owner | Verified app steward |
| Tenant-scoped access | Tenant/resource owner | Reviewer holding authority for that tenant |
| Service account/workload | Workload owner and/or resource owner | Verified new owner team/sponsor |
| SoD exception | Risk owner, security | Independent security review team |
| Unclear-source access | Governance triage | Never auto-KEEP |

### 5.1. Critical Registry Metadata

~~~yaml
resourceId: finance-reporting-data
resourceType: DATASET
tenantId: tenant-a
classification: CONFIDENTIAL
ownerIdentityId: person-501
ownerTeamId: finance-data-stewards
ownershipVersion: 12
ownerEffectiveFrom: "2026-11-01T00:00:00+07:00"
reviewPolicyId: finance-review-policy
reviewPolicyVersion: 4
fallbackAuthority: security-data-governance
~~~

This is **illustrative YAML**. Never treat an `ownerTeamId` passed in a user request body as verified approval authority. Require a sourced registry with change controls and audit.

### 5.2. Snapshot Timestamp vs. Current Owner

A campaign may take a snapshot on Nov 1 and finish Nov 30. If the owner changes on Nov 15:

- Retain the snapshot to **explain why the item was initially routed**.
- Workflow must check **current authority** before allowing the old reviewer to decide.
- Pending items may transfer to the new owner.
- A decision validly made prior to the owner change must not be silently rewritten in history; exceptions or re-reviews require new events.

**Snapshots are historical evidence; current ownership is an authority input at decision time.**

## 6. Eligibility Conditions for an Alternate Reviewer

Policy can express substitution checks as:

~~~text
ALLOW substitute_review_decision WHEN
    substitute.identityStatus == ACTIVE
    AND substitute.isAuthenticated
    AND substitute.hasCurrentReviewAuthority(reviewItem)
    AND substitute.authority.validAt(now)
    AND substitute.scope.contains(
        reviewItem.resource,
        reviewItem.tenant,
        reviewItem.entitlement
    )
    AND NOT substitute.securityBlocked
    AND NOT sod.conflicts(substitute, reviewItem.beneficiary)
    AND reviewItem.status == PENDING_REVIEW
    AND campaign.status == ACTIVE
    AND now <= reviewItem.decisionDeadline
ELSE DENY
~~~

This is **pseudocode**, not syntax for any specific PBAC engine.

### 6.1. Minimum Checks

- **Identity linking:** verify actor via stable ID, not email alone.
- **Lifecycle:** reviewer is ACTIVE in an active employment/delegation.
- **Authority:** reviewer holds exact owner/delegation/fallback authority.
- **Scope:** matches resource, tenant, entitlement, environment, classification.
- **Independence:** no self-review or policy SoD violation.
- **Freshness:** manager/owner/delegation data is sufficiently current.
- **Campaign state:** item not closed and not validly decided by another.
- **Security posture:** not blocked; step-up auth satisfied if needed.
- **Auditability:** able to record why the new person gained review authority.

### 6.2. A Reviewer Need Not Own the Entire Resource

In some campaigns, a manager holds authority to confirm **need-to-know** for staff, while the data owner confirms **data classification**; swapping manager for data owner or vice versa is not automatically equivalent.

Systems must classify reviewer roles by **review purpose**. Where policy mandates **two independent reviewers**, one substitute must not fill both roles unless policy explicitly allows and SoD still holds.

## 7. What Does an Access Recertification Campaign Contain?

A **certification campaign** is a collection of review items built to re-check granted permissions across multiple systems.

~~~text
Campaign
  - campaignId, riskScope, policyVersion, deadline
  - reviewerAssignmentPolicy
  - ReviewItem A: person-101 / CRM_READ / tenant-a
  - ReviewItem B: person-102 / FINANCE_EXPORT / tenant-a
  - ReviewItem C: workload-77 / SECRET_READ / production
  - evidence + remediation + completion criteria
~~~

### 7.1. Review Item Structure

| Field | Example | Meaning |
| --- | --- | --- |
| **campaignId** | `recert-2026-q4` | Review campaign |
| **reviewItemId** | `item-8472` | Immutable per-item identifier |
| **beneficiaryIdentityId** | `person-1042` | Access holder |
| **relationshipId** | `employment-A-204` | Granting relationship |
| **targetAccountId** | `crm-acc-882` | Target application account |
| **resourceId** | `crm-customer-data` | Resource under review |
| **entitlementId** | `CRM_EXPORT` | Actual entitlement |
| **tenant/environment** | `tenant-a / production` | Access boundaries |
| **observedAt** | Timestamp | Time target access was read |
| **originalReviewerId** | `person-501` | Initially routed reviewer |
| **currentReviewerId** | `person-608` | Currently assigned reviewer |
| **assignmentVersion** | `3` | Detects item transfers |
| **reviewStatus** | `PENDING` | Decision status |
| **decisionDeadline** | Timestamp | Policy due time |
| **riskTier** | `HIGH` | Sensitivity and review depth |
| **decisionId** | Upon decision | Traces outcome |
| **remediationRef** | Upon REVOKE | Links revocation task |

### 7.2. Snapshots Can Become Stale

Access captured at campaign start may be revoked by Mover/Leaver before the reviewer decides. A reviewer must not pick KEEP to **re-grant non-existent access** simply because an old snapshot showed it.

When enforcing results, IGA must reconcile **desired access and current observed access**. Never turn recertification into accidental re-provisioning.

## 8. Recertification Decisions and Their Meaning

| Decision | Meaning | Next Action |
| --- | --- | --- |
| **KEEP / CERTIFY** | Access remains needed in viewed scope | Record rationale, optionally schedule next review |
| **REVOKE / REMOVE** | Access is no longer valid or needed | Create revoke task, verify at target |
| **MODIFY / REDUCE** | Access too broad, needs narrower scope | Convert to entitlement change with proper approval |
| **REASSIGN** | Current reviewer lacks authority to evaluate | Transfer item to new reviewer |
| **ESCALATE** | Expert/security decision required | Route to authorized tier |
| **UNDECIDED / EXCEPTION** | Insufficient data or missing reviewer | Do not conclude KEEP |
| **NO_LONGER_EXISTS** | Snapshot access no longer present at target | Verify state and close per policy |

These decisions are an **illustrative model**, not a uniform value set across all IGA platforms.

### 8.1. KEEP Grants Nothing New

KEEP certifies only an existing entitlement **within the reviewed scope**. If access was removed due to Leaver, no reviewer can use KEEP to restore out-of-policy privileges.

### 8.2. REVOKE Does Not Mean Already Removed

Distinguish:

~~~text
Reviewer decision = REVOKE
IGA remediation task = CREATED / SENT
Target entitlement = REMOVED (observed)
Effective authorization = DENIED
~~~

**Access can remain residual** if SCIM/API failed, targets hold local roles, cloud credentials, or stale tokens/sessions. Mark VERIFIED only with sufficient scoped evidence.

## 9. Reviewer Transfer Granularity

Alternate reviewers can take over at different levels:

- **Single review item:** transfer one specific privilege due to SoD or expertise gap.
- **Single beneficiary:** transfer all rights of one person when a manager changes.
- **Single resource/application:** transfer all items owned by a departing owner.
- **Single group/tenant:** transfer within an authorized group/tenant boundary.
- **Entire campaign:** rarer; only when the substitute holds full authority and oversight.

### 9.1. Why Is Broader Scope Riskier?

Transferring an **entire campaign** from specialized data owners to one IAM admin forfeits **business-knowledgeable review**. Even if an IAM admin has permissions to edit workflows, they do not automatically hold authority to decide all access rights.

Prefer **minimal reassignment**: only affected items, exact resources, exact tenants, and exact privilege types.

### 9.2. A Reviewer May Perform Only One Part

For privileged items, workflows may require:

- Manager confirms business need.
- Resource owner verifies system permissions.
- Security reviews SoD/risk conditions.

If one person leaves, **replace only that person's role**, preserving the other independent steps. Never let one substitute fulfill all three decisions unless policy explicitly allows it.

## 10. State Machine of Assignment and Review Item

Workflows must separate **reviewer assignment state** from **item decision state**.

~~~mermaid
stateDiagram-v2
    [*] --> ASSIGNED
    ASSIGNED --> PENDING_REVIEW: Campaign active
    PENDING_REVIEW --> REASSIGN_REQUESTED: Reviewer invalid / unavailable
    REASSIGN_REQUESTED --> AUTHORITY_CHECK: Resolve candidate
    AUTHORITY_CHECK --> REASSIGN_DENIED: Not authorized / SoD conflict
    AUTHORITY_CHECK --> REASSIGNED: Candidate eligible
    REASSIGNED --> PENDING_REVIEW: New assignment active
    PENDING_REVIEW --> DECIDED: Authorized reviewer decides
    PENDING_REVIEW --> ESCALATED: SLA reached
    ESCALATED --> AUTHORITY_CHECK: Resolve fallback
    DECIDED --> REMEDIATING: Decision requires revoke/modify
    DECIDED --> CLOSED: KEEP and validation complete
    REMEDIATING --> VERIFIED: Target confirms desired state
    REMEDIATING --> EXCEPTION: Target error or stale state
    VERIFIED --> CLOSED: Evidence stored
    REASSIGN_DENIED --> PENDING_REVIEW: Remains unresolved
    EXCEPTION --> REMEDIATING: Controlled retry
    CLOSED --> [*]
~~~

The diagram is a logical model. Some IGA engines use different states; the rule is **never record a valid review decision while assignment/authority is invalid**.

### 10.1. Invariants to Maintain

1. An item has **one valid reviewer set** per review type and policy at any moment; multi-reviews must log roles clearly.
2. Old reviewers cannot decide once assignment transferred and old authority ended.
3. Decisions cannot **jump from `REASSIGN_REQUESTED` to `KEEP`**.
4. Reassignment never silently alters prior decisions.
5. Closed items cannot be arbitrarily reopened; require an audited appeal/re-review flow.
6. Revoke tasks must bind to exact **`decisionId`, `entitlementId`, and observed target state**.
7. Timeout or missing reviewer never means KEEP.
8. If policy/ownership data is insufficient, items stay unresolved or escalated; never auto-certify.

## 11. Safe Alternate Reviewer Routing

### 11.1. Suggested Resolution Order

1. **Current authoritative reviewer:** active manager or owner if policy merely needs an assignment refresh.
2. **Valid delegated reviewer:** authorized delegate for the exact item/resource, duration, and risk tier.
3. **Configured fallback authority:** backup person/group named in registry/policy.
4. **Independent governance escalation:** security/IGA team resolving ownership or SoD conflicts.
5. **Unresolved/exception:** no suitable reviewer found; keep pending, never certify.

This is an **example order**, with no mandatory standard precedence. Some high privileges route to **security reviewer** first or disallow manager delegation.

### 11.2. Resolvers Must Not Trust Request-Supplied Emails

~~~text
reviewerCandidate =
    authoritativeRegistry.resolve(
        item.resourceId,
        item.beneficiaryRelationship,
        item.entitlement,
        item.riskTier,
        item.tenantId,
        trustedNow
    )
~~~

**Never** accept `newReviewerEmail` from the reviewed user as sufficient routing proof. A system may accept a suggestion, yet must **verify authority server-side**.

### 11.3. The “Delegation Loop” Problem

A delegates to B, B delegates to C, C sends back to A. Without chain limits, accountability blurs and SoD can be bypassed.

Define **delegation depth, re-delegation permissions, cycle checks, expiry, and delegator authority conditions**. The safest approach usually prohibits sub-delegation unless policy explicitly permits it.

## 12. Temporary Delegation vs. Formal Reassignment

### 12.1. Delegation

**Delegation** is normally time-bound, while the original actor may remain the accountable reviewer. For example, a manager takes 7 days of leave and delegates only low-risk read review items.

~~~json
{
  "delegationId": "review-deleg-7001",
  "delegatorIdentityId": "person-501",
  "delegateIdentityId": "person-608",
  "allowedCampaignIds": ["recert-2026-q4"],
  "allowedResourceIds": ["crm-customer-data"],
  "allowedRiskTiers": ["LOW", "MEDIUM"],
  "validFrom": "2026-11-24T00:00:00+07:00",
  "validUntil": "2026-12-02T00:00:00+07:00",
  "status": "ACTIVE"
}
~~~

This is **illustrative JSON**, not a standard schema.

### 12.2. Reassignment

**Reassignment** changes who directly bears review responsibility for the item—typically used when owners/managers change or the old reviewer became Leaver. Record **`previousReviewer`, `newReviewer`, `reason`, `effectiveAt`, `assignmentVersion`, initiating actor/system, and authority evidence**.

### 12.3. Separating History from Current State

An item may pass through:

~~~text
Campaign item-8472:
  Assigned to A at creation
  Delegated to B for absence
  B did not decide
  A became Leaver
  Reassigned to C as current resource owner
  C decided REVOKE
  Target confirmed removal
~~~

Preserve all events; never overwrite `reviewerId=C` and lose A/B and the transfer reasons. **Assignment history is part of decision validity evidence.**

## 13. IdP/SSO and Verifying Substitute Authority

An alternate reviewer must be authenticated as an accountable workflow user.

- **IdP/SSO** proves the principal, potentially requiring MFA/step-up per risk level.
- IGA links `issuer + subject` to trusted **`identityId`** and working relationship.
- **PBAC/RBAC/ABAC** evaluates `review.decision` permission on the review item.
- Backend **PEP** enforces policy right when KEEP/REVOKE is clicked.
- Owner/delegation data comes from protected registries or APIs.
- Audit records the **actual acting actor**, never pretending the original reviewer decided.

### 13.1. Email Deep Links Do Not Grant Authority

Reminder emails may link to the review portal. Forwarding a link must never let another recipient decide merely by knowing the URL.

Enforce **server-side authentication, anti-CSRF/replay protection, audience-scoped sessions, and authorization on `reviewItemId`**.

### 13.2. Never Allow Reviewer Replacement via Payload Tampering

Example unsafe request:

~~~json
{
  "reviewItemId": "item-8472",
  "newReviewerIdentityId": "requester-self",
  "reason": "urgent",
  "approveImmediately": true
}
~~~

The backend must never trust a sender claiming permission to change reviewers or immediately KEEP. Provide a dedicated **request substitution** API verifying the requester's authority to reassign, candidate eligibility, and item state before updating.

## 14. SoD Policies and Preventing Self-Certification

**Segregation of Duties (SoD)** prevents role combinations creating conflicts of interest.

### 14.1. Typical Conflicts

| Scenario | Risk | Control |
| --- | --- | --- |
| Reviewer = beneficiary | Access holder self-certifies | Independent reviewer |
| Reviewer previously granted the bad access | Incentive to hide errors | Independent second review per policy |
| Delegate belongs to group receiving same privilege | Conflict of interest | SoD review |
| New manager did not manage person at review time | Decision lacks proper authority | HRIS current manager check |
| Resource owner became Leaver | Owner authority ended | Registry update/reassignment |
| Reviewer can edit owner registry | Self-elevates authority | Governance SoD, owner-change audit |
| One person approves both need-to-know and security exception | Lacks independent control | Dual approval/role separation |
| Reviewer tries transferring to an “easy” colleague | Approval shopping | Restrict candidate sources and reasons |
| Reviewer deletes audits/edits own decisions | Untraceable | Immutable audits and segregated privileges |

### 14.2. What Counts as Self-Review?

Not only `reviewerIdentityId == beneficiaryIdentityId`. Depending on system, also check if the reviewer:

- Is **owner of a service account** and benefits from its access.
- Can edit source data making the role appear valid.
- Primary-administers a shared admin account and self-certifies without independence.
- Has a special relationship controlled by policy.

**SoD depends on risk level and organizational rules.** Do not assume all self-reviews are prohibited identically, yet privileged rights must carry commensurate independent controls.

### 14.3. Do Not Evade SoD via Alternate Account Names

If someone has two accounts (corporate and privileged), comparing differing usernames misses self-review. Link both to the same **`identityId`** or governed principal relationship.

## 15. What Should an Alternate Reviewer See?

Reviewers need **enough context to decide**, not visibility into every item across the campaign or tenant.

A review UI should scope display to:

- Beneficiary, department, employment status, current manager.
- Resource/application, permission/role, tenant, environment, classification.
- Business justification/owner, initial grant date, last-used signal if reliable.
- Entitlement expiration, linked project/contract, SoD flags.
- Prior cycle's decision and rationale (if policy allows viewing).
- Reviewer assignment info, substitution basis, and expiry.
- KEEP, REVOKE, REDUCE, ESCALATE buttons per privilege and state.

**Last-used=never does not prove access is unnecessary**; emergency or standby rights are rarely used yet valid. Likewise, frequent usage does not justify keeping access that violates SoD or security policy.

### 15.1. Separating Sensitive Data in the UI

A reviewer authorized to review access to a dataset **is not automatically permitted to read the dataset's full contents**. Minimize PII, display only needed metadata, and audit reviewer views of review data.

### 15.2. View Permission vs. Decision Permission

An investigator may view evidence without being allowed to KEEP/REVOKE. A substitute may read items within one tenant without bulk-reviewing others' access.

## 16. SLAs, Review Deadlines, and Escalation

Campaigns typically track these milestones:

| Milestone | Meaning |
| --- | --- |
| **campaignStartAt** | Review begins |
| **reviewDueAt** | Item/group deadline |
| **reminderAt** | Reviewer reminder point |
| **escalationAt** | Routing point to backup authority per policy |
| **reassignmentEffectiveAt** | Time new reviewer gained authority |
| **decisionAt** | Time decision was recorded |
| **remediationDueAt** | Deadline to remove access after REVOKE |
| **verifiedAt** | Time target was verified |
| **campaignCloseAt** | Cycle close after checking exceptions |

### 16.1. Timeout Is Not KEEP

A serious error is defaulting unreviewed items past deadline to **KEEP** just to report 100% completion. If auto-certification exists for low-risk rights, it must be an **owner-pre-approved policy** with explicit scope/risk and audit.

For privileged/sensitive rights, overdue status should trigger **escalation, suspension, or policy-driven revocation**, never automatic granting.

### 16.2. Alternate Reviewers Must Not Reset SLA Clocks

On reassignment, define whether to **keep the old deadline or grant limited extra time** by risk. Never allow repeated reassignment to indefinitely postpone reviewing an uncertified privilege.

### 16.3. Deadlines and Timezones

Use timezone-aware timestamps, business calendars if needed, and trusted clocks. Never judge reviewer lateness from browser `Date.now` or a timezone guessed from department name.

## 17. Alternate Reviewers When the Original Reviewer Is a Mover

**Mover** can change department, manager, app owner, or span of control. The old reviewer stays ACTIVE yet loses authority over former staff/resources.

### 17.1. Manager Transfers Departments

~~~text
Nov 01:
  Manager A manages employee-1042
  Campaign creates review item CRM_READ -> reviewer A

Nov 15:
  HRIS updates employee-1042's manager to B
  Reviewer A stays ACTIVE yet no longer manages employee-1042

Nov 20:
  A opens old email link to click KEEP
~~~

The workflow must **check current manager authority at decision time**; if A lost authority, deny the action and transfer to B or policy fallback.

### 17.2. Do Not Only Overwrite `reviewerId`

When transferring reviewers:

1. Confirm HRIS event/ownership change is effective.
2. Identify exactly which items are impacted.
3. Verify the replacement matches the required reviewer kind (manager, owner, security).
4. Evaluate SoD/self-certification.
5. Apply new assignment with version and effective timestamp.
6. Revoke old reviewer's ability to decide transferred items.
7. Securely notify the new reviewer without leaking data.
8. Audit reason, source event, scope, and deadline.
9. Ensure already-valid past decisions remain historically intact.

### 17.3. Access Remaining After Beneficiary Mover

If the **access holder** becomes Mover, items may need immediate re-evaluation rather than waiting until campaign end. Old department privileges may require revocation. Alternate reviewers must never click KEEP on snapshots where job justification already ended.

**Reviewer Mover** impacts *decision authority*; **beneficiary Mover** impacts *entitlement validity*. The two events differ and need separate handling.

## 18. Alternate Reviewers When a Reviewer Becomes Leaver

When a reviewer leaves the company, sign-in and decision rights must follow the **Leaver lifecycle**, rather than waiting for them to finish remaining items.

### 18.1. Suggested Handling Sequence

~~~mermaid
flowchart TD
    H["HRIS: reviewer Leaver effectiveAt"] --> I["IGA: identify reviewer assignments"]
    I --> R["Revoke reviewer permissions per scope"]
    I --> C["Inspect pending review items"]
    C --> V{"Resolve new owner/manager?"}
    V -->|"Yes"| S["Validate candidate, SoD, delegation"]
    V -->|"No"| E["OWNER_UNRESOLVED / escalation"]
    S --> A["Reassign per item + assignmentVersion"]
    A --> N["Notify new reviewer"]
    N --> D["Authenticated review decision"]
    D --> X["Remediation + readback"]
    R --> AUD["Audit/reconciliation"]
    E --> AUD
    A --> AUD
    X --> AUD
~~~

### 18.2. Stale Privileges and Stale Sessions

- IdP disables new logins yet a local IGA session may still be unexpired.
- Role `CERTIFICATION_REVIEWER` may still exist in the app.
- Old notification emails still hold item links.
- Tokens/sessions issued before Leaver may not have expired.

The review API PEP must check **current authority on `reviewItemId`**, not merely a reviewer claim inside an old token.

### 18.3. Decisions Made Before Leaver

If reviewer A validly selected KEEP **before `effectiveAt`**, do not overwrite audit history with B when A leaves. A **re-review** may be needed if policy or access data changed, yet it must create a new decision/event preserving history.

If reviewer A clicks KEEP **after losing authority**, treat the decision as **unauthorized/stale** rather than recording validity just because an API returned HTTP 200.

## 19. Joiners and Onboarding New Reviewers

An alternate reviewer also has an identity lifecycle. Someone newly named resource owner may not yet have completed onboarding and training on the privileges to review.

### 19.1. Criteria to Admit New Reviewers

- Identity verified and properly correlated.
- Employment/contract relationship ACTIVE.
- Registry confirms active owner/manager or delegation.
- Granted recertification tool access without overly broad privileges.
- Supplied sufficient metadata to review (purpose, data classification, entitlement).
- Trained or guided on process where policy requires.
- Knows how to handle KEEP, REVOKE, ESCALATE, and UNKNOWN.
- Has support case access when info is missing.
- Authenticated at sufficient assurance for sensitive decisions.

### 19.2. Preboarding and Reviewer Rights

Creating an IGA account prior to start date does not mean they may decide others' access before `effectiveAt`. A preboarding reviewer should gain active assignments only after eligibility begins, or use another fallback.

### 19.3. Reviewer Onboarding Does Not Grant Access to Target Resources

Reviewers may view **permission metadata** to evaluate without **automatically gaining access to underlying data** or receiving the same role under review. Avoid granting sensitive entitlements merely so a reviewer can review.

## 20. Alternate Reviewers and the Reviewed Subject's Lifecycle

Mid-campaign, a beneficiary may experience **Joiner, Mover, Leaver, security block, contract end, or rehire**.

### 20.1. Review Items Are Not Permanent Copies of Access

Example:

~~~text
01/11  CRM_READ captured in campaign
08/11  Beneficiary Movers out of CRM; IGA creates revoke
10/11  SCIM removes CRM_READ
12/11  Item still pending in reviewer inbox
14/11  New reviewer opens item and picks KEEP
~~~

If IGA uses KEEP to re-grant access, that is a design bug. **Recertification never re-provisions entitlements** once observed state changed due to a valid lifecycle event.

### 20.2. Leaver While Awaiting Review

A Leaver's entitlements must execute under offboarding policy without waiting for a reviewer to pick REVOKE. The review item may be marked **`NO_LONGER_APPLICABLE` / `AUTO_REVOKE_PENDING`** and audited per system semantics, yet **expired access must never turn into KEEP**.

### 20.3. Rehire

A rehired person may reuse a linked identity under a new employment relationship. Approvals/reviews from the prior relationship do not carry over automatically. IAM must compute entitlements from current status and newly approved job roles.

## 21. Backup Reviewers for Sensitive Resources and Data

Specialized privileges may be unsuitable for generic managers or IAM operators to review.

| Entitlement | Preferred Reviewer | Fallback / Supplement |
| --- | --- | --- |
| Team-based CRM read | Manager or CRM owner per policy | Skip-level manager/valid CRM steward |
| Customer data export | Accountable data owner | Data governance + security |
| Financial data modification | Business/data owner | Finance risk/SoD reviewer |
| Cloud organization admin | Cloud platform owner | Independent PAM/security reviewer |
| IAM `role.grant` | IAM resource owner and security | Privileged governance authority |
| Secret read/manage | Secret owner | Secrets platform/security |
| Production DB admin | Database owner | DBA lead and security per policy |
| Cross-tenant access | Each tenant owner / data steward | Multi-party escalation, never auto-KEEP |

### 21.1. Insufficient Authority Is a Reason to ESCALATE

An alternate reviewer may confirm a user needs access yet not know whether data may cross legal entities. They should **ESCALATE** to an authoritative and competent party rather than picking KEEP to satisfy KPIs.

### 21.2. Multi-Party Review

For high-risk resources, workflows may require **two independent decisions**:

~~~text
Need-to-know review: Manager
Resource classification review: Data Owner
Security/SoD exception: Security Reviewer (if triggered)
~~~

If the manager goes on leave, the alternate reviewer completes **only the manager step**, never completing the data owner or security step on their behalf.

## 22. Alternate Reviewers for Service Accounts and Workloads

**Service accounts, bots, CI/CD pipelines, and managed identities** can carry huge privileges without an employee line manager.

### 22.1. Selecting Workload Reviewers

- **Workload owner/team:** confirms service still runs and needs permissions.
- **Resource owner:** evaluates APIs, secrets, databases, or cloud resources accessed.
- **Security/PAM:** inspects privileged scopes, credential lifetimes, and SoD.
- **Platform owner:** checks infrastructure config and workload lifecycle.

If the workload owner becomes Mover/Leaver, never randomly assign an arbitrary admin. Verify the **new owning team or sponsor**.

### 22.2. Information Reviewers Need

| Attribute | Example | Meaning |
| --- | --- | --- |
| **workloadPrincipalId** | `pipeline-prod-deploy` | Actual principal |
| **workloadOwner** | `platform-team` | Accountable party |
| **resource / scope** | `cluster-prod:deploy.write` | Access under evaluation |
| **environment** | `production` | Sensitivity |
| **credentialType / expiry** | Federation / short-lived | Residual credential risk |
| **lastExecutionAt** | Trusted timestamp | Operational need |
| **projectStatus** | ACTIVE / RETIRED | Basis for retention |
| **approvalRef** | Workload/resource owner record | Authority |
| **rotation/revocation** | Tasks and outcomes | Remediation evidence |

### 22.3. Do Not Shut Down Production Workloads by Mistake

If a reviewer does not know what a workload does, **ESCALATE** to the technical owner before revoking disruptive rights. Yet never default to indefinite KEEP out of fear of impact; apply risk assessment, timelines, and monitoring.

### 22.4. Orphan Accounts

A service principal lacking an owner or tied to a retired app may be an **orphaned identity**. Recertification must find an owner, assess purpose, and revoke unneeded rights after impact checks, rather than auto-approving due to non-response.

## 23. Replacing Reviewers in a Multi-Tenant Campaign

Where scope spans multiple tenants/legal entities, reviewer A may hold authority in `tenant-a` but not `tenant-b`.

~~~text
review item 1: CRM_READ / tenant-a
review item 2: CRM_READ / tenant-b

candidate reviewer: tenant-a owner

Outcome:
  item 1 -> may be assigned if eligible
  item 2 -> must not automatically transfer alongside item 1
~~~

### 23.1. Blocking Cross-Tenant Assignments

- Pull resource/tenant context from a trusted registry, never client headers.
- Bind each item to exact `tenantId, resourceId, entitlementId`.
- Resolvers validate permissions in the exact tenant.
- Backend PEP protects both viewing review metadata and submitting decisions.
- Queries must filter by tenant/resource scope rather than exposing the full campaign to one reviewer.
- Bulk reassignment must evaluate every item individually.

### 23.2. Differing Policies Across Legal Entities

One legal entity may require a data owner, while another permits manager review. Do not apply a generic fallback reviewer that bypasses entity-specific legal/organizational rules; store matching **policy version and jurisdiction/scope**.

## 24. Backend API and Policy Patterns for Reassignment

The following examples are **illustrative pseudocode**. They are not standard APIs for any IGA product and require proper transactions, sessions, error handling, events, and auditing in real implementations.

### 24.1. Reassignment Request Contract

~~~json
{
  "campaignId": "recert-2026-q4",
  "reviewItemIds": ["item-8472"],
  "requestedCandidateIdentityId": "person-608",
  "reasonCode": "PRIMARY_REVIEWER_LEAVER",
  "justification": "manager transition",
  "expectedAssignmentVersion": 2
}
~~~

This is **proposed input data**, not validated authority. Backend must check **requester permission to request reassignment**, real candidate authority, and transferable item state.

### 24.2. Sample Routing Algorithm

~~~text
resolveSubstitute(item, trustedContext):
    require item.campaign.status == ACTIVE
    require item.reviewStatus == PENDING
    require item.resource.isManaged()
    require item.identityLinkIsVerified()

    candidates = trustedRegistry.findAuthorizedReviewers(
        resourceId = item.resourceId,
        entitlementId = item.entitlementId,
        tenantId = item.tenantId,
        relationshipId = item.beneficiaryRelationshipId,
        reviewRole = item.requiredReviewerRole,
        at = trustedNow()
    )

    candidates = filter candidates WHERE
        candidate.active
        AND candidate.authorityValid
        AND candidate.authorityScopeMatches(item)
        AND NOT candidate.securityBlocked
        AND NOT sod.conflicts(candidate, item.beneficiary)

    IF candidates is empty:
        return OWNER_UNRESOLVED

    return chooseAccordingToApprovedRoutingPolicy(candidates)
~~~

**Never** add a final fallback `return campaignCreator`, because a campaign creator does not inherently hold authority across all resources.

### 24.3. Java/Spring Pseudocode Sample

~~~java
// Illustrative types and service; not buildable production code.
@Service
class ReviewReassignmentService {

    private final ReviewItemRepository items;
    private final ReviewerAuthorityService authority;
    private final SodPolicy sod;
    private final ReviewEventOutbox outbox;

    @Transactional
    public ReassignmentResult reassign(
            AuthenticatedActor actor,
            String reviewItemId,
            String candidateIdentityId,
            long expectedVersion,
            String reasonCode) {

        ReviewItem item = items.findForUpdate(reviewItemId);

        if (!item.isPending() || item.assignmentVersion() != expectedVersion) {
            return ReassignmentResult.denied("STALE_ITEM_OR_VERSION");
        }

        if (!authority.mayInitiateTransfer(actor, item)) {
            return ReassignmentResult.denied("TRANSFER_NOT_AUTHORIZED");
        }

        if (!authority.mayReview(candidateIdentityId, item)
                || sod.conflicts(candidateIdentityId, item)) {
            return ReassignmentResult.denied("CANDIDATE_NOT_ELIGIBLE");
        }

        item.transferTo(candidateIdentityId, reasonCode);
        items.save(item);
        outbox.appendReviewerTransferred(item.id(), item.assignmentVersion());

        return ReassignmentResult.accepted(item.id());
    }
}
~~~

**Classes, methods, and injections are illustrative.** In implementation:

- Use `authenticatedActor` from security context, never trusting an `actorId` in the request body.
- `findForUpdate` or optimistic concurrency must match database guarantees.
- Persist assignment change and outbox event **atomically** in the transaction.
- Never fire emails/SCIM calls directly inside DB transactions in a way that risks duplicate side effects.
- The `decideReviewItem` endpoint PEP must **re-verify current reviewer authority**, even if the UI already transferred it.
- Enforce SoD and tenant/authority checks server-side; never check only matching usernames.
- Prevent actors from switching review items and retaining stale rights.

## 25. Concurrency, Idempotency, and Replay

### 25.1. Race Between Old Reviewer and New Reviewer Deciding

~~~text
10:00:00  Reviewer A opens item in old session
10:00:01  Campaign manager reassigns item from A to B
10:00:02  Reviewer B opens item, valid authority
10:00:03  Reviewer A clicks KEEP in stale UI
10:00:04  Reviewer B clicks REVOKE
~~~

If the backend checks only whether the user was *ever* a reviewer, both decisions might save, creating conflict. Enforce:

- **Assignment version** in decision requests.
- Check current authority at commit time.
- Atomic compare-and-set on item status/version.
- Conflict resolution and auditing rules.
- Force UI refresh when assignment changes.
- Prevent stale decisions from creating/recreating entitlements outside desired state.

### 25.2. Idempotency

Retries on decision submission happen on network timeouts. Use an idempotency key bound to **actor, item, `assignmentVersion`, and decision payload**.

If the same request arrives twice, only one applies. Yet **idempotency does not replace authorization**: an old REVOKE event replayed after an item was properly reopened must still evaluate current state.

### 25.3. Approval Shopping and Decision Replay

If reviewer A already chose REVOKE per policy, transferring the item to reviewer B to obtain KEEP must go through a governed **appeal/re-review**, not normal reassignment.

Keep the old decision, dispute rationale, reopen approver, and version links. Never erase history so a new decision looks like the first one.

## 26. Revoking Access After an Alternate Reviewer's Decision

An alternate reviewer may select REVOKE on an existing entitlement. Follow-up belongs to the **remediation workflow**, never ending at the decision button.

### 26.1. REVOKE Flow

~~~mermaid
sequenceDiagram
    autonumber
    actor R as Substitute reviewer
    participant IGA as Review/IGA
    participant PDP as Authorization policy
    participant CON as SCIM/API connector
    participant TARGET as Target application
    participant AUD as Audit/Reconciliation

    R->>IGA: REVOKE reviewItemId + assignmentVersion
    IGA->>PDP: Check actor, SoD, scope, state
    PDP-->>IGA: Valid decision
    IGA->>IGA: Save decision and remediation task
    IGA->>CON: Remove entitlement from exact account
    CON->>TARGET: Revoke group/role/account per scope
    TARGET-->>CON: Result
    CON-->>IGA: Applied / failed / unknown
    IGA->>TARGET: Read observed entitlement
    TARGET-->>IGA: Observed state
    IGA->>AUD: Decision + actual outcome + exception
~~~

### 26.2. Decision REVOKE Does Not Mean Access Ended

~~~text
REVIEW_DECISION = REVOKE
REMEDIATION_TASK = SENT
TARGET_ROLE = STILL_PRESENT
ACCESS_TOKEN = STILL_VALID
PEP_DECISION = PERMIT (if only stale role checked)
~~~

This represents **residual access**. Follow up per risk: remove role, invalidate sessions/tokens where supported, enforce current-state policy, and verify target APIs.

### 26.3. Revocation May Require Impact Assessment

For production workloads or break-glass accounts, REMOVE decisions should invoke **accountable change control**, without leaving dangerous access indefinitely. Narrow scope, temporarily block privileged actions, track exceptions, and set owned completion deadlines.

## 27. Integrating IdP/SSO, SCIM, RBAC/ABAC, and PBAC

### 27.1. Do Not Mix Component Responsibilities

| Component | Relation to Alternate Reviewers | Does Not Guarantee Alone |
| --- | --- | --- |
| **HRIS/identity registry** | Status, manager, working relationships | Resource authority if registry is absent |
| **IdP/SSO** | Authenticates reviewer, MFA/step-up | Permission to recertify an item |
| **IGA campaign** | Creates items, routing, decisions, remediation | Target enforced revocation |
| **Ownership/delegation registry** | Owner/manager/delegate authority | App tokens/sessions lost access |
| **RBAC** | Scoped REVIEWER/CERTIFICATION_ADMIN roles | Guarantee against self-review |
| **ABAC/PBAC** | Policies evaluating identity, item, tenant, time, risk | Enforcement if API bypasses PEP |
| **SCIM/API/Directory** | Adds/removes target entitlements | Instant runtime blocking |
| **PAM/cloud control plane** | Privileged sessions, JIT grants, resource policies | Recertification handles all credentials |
| **Reconciliation/audit** | Compares decisions vs. target outcomes | Blocks access if PEP still allows |

### 27.2. Backend Policy Enforcement

When a reviewer clicks KEEP, the endpoint must enforce:

~~~text
canDecideReview(actor, item) =
    authenticated(actor)
    AND actor.lifecycle == ACTIVE
    AND actor.currentReviewAuthority(item)
    AND item.assignmentVersion == request.expectedVersion
    AND item.status == PENDING
    AND NOT sod.conflict(actor, item)
    AND item.tenant == actor.authorizedTenantScope
    AND policy.isActiveAt(decisionTime)
~~~

Pseudocode. **Never trust client payloads sending `reviewer=manager` or `decision=KEEP` to self-authorize.** Enforce server-side on every request.

### 27.3. Impact on Tokens and Sessions

A Leaver reviewer may still hold a cryptographically valid access token, yet the API must block them once authority ends. A beneficiary with an approved REVOKE may still hold a token carrying old roles; resource PEPs need **current entitlement checks, revocation/introspection/short TTLs, or session invalidation** matching risk and platform support.

## 28. Auditing, Evidence Chains, and Privacy

Every reviewer swap needs **rationale, authority, initiating actor, before/after state, item scope, and timestamp**.

### 28.1. Sample Reviewer Transfer Event

~~~json
{
  "eventType": "REVIEWER_REASSIGNED",
  "campaignId": "recert-2026-q4",
  "reviewItemId": "item-8472",
  "previousReviewerIdentityId": "person-501",
  "newReviewerIdentityId": "person-608",
  "initiatedByIdentityId": "iga-governance-operator",
  "reasonCode": "PRIMARY_REVIEWER_MOVER",
  "authoritySource": "resource-owner-registry",
  "authorityVersion": 12,
  "approvalRef": "reassign-approval-120",
  "assignmentVersionBefore": 2,
  "assignmentVersionAfter": 3,
  "policyVersion": "recert-routing-v4",
  "occurredAt": "2026-11-23T10:00:00+07:00"
}
~~~

This is **illustrative JSON**, not a universal IGA product schema.

### 28.2. Sample Decision Event

~~~json
{
  "eventType": "ACCESS_RECERTIFICATION_DECISION",
  "campaignId": "recert-2026-q4",
  "reviewItemId": "item-8472",
  "beneficiaryIdentityId": "person-1042",
  "actorReviewerIdentityId": "person-608",
  "originalReviewerIdentityId": "person-501",
  "reassignmentRef": "reassign-120",
  "assignmentVersion": 3,
  "entitlementId": "CRM_EXPORT",
  "resourceId": "crm-customer-data",
  "tenantId": "tenant-a",
  "decision": "REVOKE",
  "reasonCode": "NO_LONGER_REQUIRED",
  "decisionAt": "2026-11-23T10:15:00+07:00",
  "remediationTaskId": "revoke-task-2882"
}
~~~

### 28.3. Preserving Timeline and Authority

An investigation must prove:

1. Who was initially assigned, under what policy?
2. Why was reviewer replacement needed?
3. Who authorized the change and under what authority?
4. Did the new reviewer hold sufficient rights and zero SoD conflicts at decision time?
5. Which decision was recorded on which entitlement/resource?
6. How did the target execute the decision?
7. If residual access occurred, when was the exception addressed?

Never store raw ID/access/refresh tokens, session cookies, passwords, OTPs, private keys, or unneeded data in audits. PII needs proper retention and access controls.

### 28.4. Never Overwrite the Actor

If manager A was primary reviewer yet B was delegated and personally clicked REVOKE, **`actorReviewerIdentityId` must be B**. Keep A in an original/delegator field if needed; never attribute the decision to A to make it look un-substituted.

## 29. Reconciliation and Controlling Residual Access

**Reconciliation** compares desired access, target access, and execution evidence.

| Review Decision / Desired State | Observed State | Conclusion |
| --- | --- | --- |
| Valid KEEP | Access matches scope, subject ACTIVE | MATCH within scope |
| REVOKE | Role remains in SaaS | RESIDUAL_ACCESS |
| REVOKE | Role removed yet privileged session remains | SESSION_RESIDUAL |
| KEEP by unauthorized reviewer | Access remains | INVALID_DECISION needing handling |
| Item PENDING past due | Access still exists | OVERDUE_RISK, no auto-KEEP |
| Beneficiary Leaver | SaaS account ACTIVE | LIFECYCLE_VIOLATION |
| Unresolved service owner | Service principal holds admin role | OWNER_GAP |
| Target unresponsive | Actual access unverified | UNKNOWN, never PASS |
| Old reviewer retains decision right | API permits action on transferred item | REVIEWER_AUTHORITY_DRIFT |

### 29.1. When to Close Items and Campaigns?

- Decisions made by authorized actors.
- If REVOKE/MODIFY, remediation has evidence or exception has an owner per campaign criteria.
- SoD, lifecycle, and scope align.
- All undecided items are explicitly documented rather than forced to KEEP.
- Audit preserves assignments, decisions, and target states.
- Privileged/residual access is handled per risk.

A campaign may close administratively with **approved and tracked exceptions**, yet must never claim “100% of access verified secure” while UNKNOWN/RESIDUAL rights persist.

## 30. Alternate Reviewer KPIs

| Metric | Meaning | What to Avoid |
| --- | --- | --- |
| **Reassignment rate** | Share of items changing reviewers | Do not assume lower is always better |
| **Correct substitute authority rate** | Substitutes with verified authority | Counting successful status flips alone |
| **Reassignment latency** | Time from cause to valid assignment | Leaving reviews stalled after Leaver |
| **Owner-unresolved count** | Items without verifiable owner | Auto-approving to clear backlog |
| **Self-review blocked** | SoD blocks triggered properly | Ignoring beneficiary identity links |
| **Stale reviewer decision attempts** | Old reviewers attempting post-transfer decisions | Fix PEP/caching issues |
| **Overdue unreviewed items** | Overdue items lacking decisions | Merging UNKNOWN into KEEP |
| **Decision reversal/appeal rate** | Count of disputed decisions | Deleting old decision history |
| **Reviewer workload distribution** | Item volume per reviewer and risk | Bulk-assigning sensitive access |
| **REVOKE-to-verified latency** | From decision to actual access removal | Measuring only connector dispatch time |
| **Leaver reviewer reassignment coverage** | Share of Leaver reviewer tasks handled | Counting disabled IdP account as finished |
| **Audit evidence completeness** | Presence of actor, reason, owner source, policy, outcome | Logging excessive PII/secrets |
| **Privileged entitlement residual count** | Privileges persisting post-REVOKE | Looking only at portal decisions |
| **Workload ownership coverage** | Service accounts with proper reviewers | Dumping everything on IAM admins |

KPIs need **clear denominators** and risk breakdowns, not just counting how often new reviewers click KEEP.

## 31. Case Study: Replacing Reviewers Mid-Quarterly Campaign

An enterprise runs its **Q4/2026** recertification campaign across CRM, Finance, and cloud. HRIS supplies managers, a resource catalog holds owners; IdP/SSO authenticates reviewers, and SCIM/APIs enforce revocation.

### 31.1. Case A – Manager on Leave

- Campaign generates 120 review items for Manager A.
- A takes two weeks' leave; policy permits temporary delegation for low/medium-risk CRM items.
- Delegated reviewer B is verified and not a beneficiary of the items.
- Workflow reassigns only the 100 in-scope CRM items, routing 20 cloud admin items to security escalation.
- B decides KEEP/REVOKE under B's own actor identity.
- Items still undecided at deadline stay pending and escalate per policy.

**Lesson:** delegation applies only within **valid boundaries**, never automatically unlocking every entitlement.

### 31.2. Case B – Resource Owner Mover

- Finance Data Owner C transfers departments and loses ownership at 10:00.
- C has 18 pending Finance items; C's browser session remains open.
- Ownership registry designates D as the new owner.
- Workflow reassigns with audit and bumps `assignmentVersion` from 2 to 3.
- C clicks KEEP at 10:05 on the stale page; backend returns **DENY STALE_ASSIGNMENT**.
- D reviews and REVOKEs 3 unneeded privileges; connector executes and reads back at target.

**Lesson:** changing reviewers requires **blocking stale decisions**, not merely emailing someone new.

### 31.3. Case C – Reviewer Leaver and Beneficiary Mover

- Reviewer E departs; IdP disabled.
- Beneficiary F recently Moved out of Operations while an old cloud role lingered.
- Cloud security fallback reviewer is verified to review the privileged item.
- Rather than clicking KEEP from the snapshot, the reviewer checks current roles/approvals and decides REVOKE.
- PAM/cloud IAM removes the scoped role, handles sessions/tokens, and reconciliation verifies zero effective access remains.

**Lesson:** both reviewed privileges and reviewer authority **have lifecycles**; stale state must never be reused.

### 31.4. Case D – Orphan Service Account

- A production pipeline holds a secret-reading role, yet its workload owner became Leaver.
- Campaign sees the owning team no longer holds valid status.
- Does not auto-assign the campaign creator as reviewer.
- IGA flags `OWNER_UNRESOLVED`, requiring the platform team to confirm a new owner and security to review impact.
- After confirming purpose, the owner sets narrow scope and expiry; excess privileges are revoked without breaking the production pipeline.

**Lesson:** alternate reviewers must tie to **real accountability and business context**, not merely closing campaigns.

## 32. Negative and End-to-End Test Matrix

| Case | Scenario | Expectation |
| --- | --- | --- |
| 1 | Reviewer A is beneficiary of item | DENY self-review if SoD prohibits |
| 2 | Alternate reviewer outside tenant | DENY view/decision |
| 3 | Leaver reviewer retains valid SSO token | DENY decision |
| 4 | Mover reviewer loses owner role | DENY on old items, reassign |
| 5 | Expired delegate | DENY |
| 6 | Candidate lacks clearance for classification | DENY or restricted context per policy |
| 7 | Candidate in IAM Admin group lacking review authority | DENY |
| 8 | Requester sends `newReviewerIdentityId=self` | DENY if lacking authority |
| 9 | Transfer whole campaign to manager scoped to one team | Block out-of-scope items |
| 10 | Old reviewer clicks KEEP after `assignmentVersion` changed | DENY stale action |
| 11 | Two reviewers decide simultaneously during race | One valid commit, conflict audited |
| 12 | Owner registry unreachable | OWNER_UNRESOLVED/exception, no auto-KEEP |
| 13 | REVOKE item transferred to another reviewer to get KEEP | Blocked/requires governed appeal/re-review |
| 14 | CLOSED item resubmitted | DENY replay |
| 15 | Reviewer unresponsive at deadline | Escalate/exception, no auto-KEEP |
| 16 | Beneficiary Leaver while item pending | Never use KEEP to re-grant |
| 17 | Beneficiary Mover, old role removed | Do not re-provision from snapshot |
| 18 | SCIM times out on revoke | UNKNOWN, idempotent retry and readback |
| 19 | Target role removed yet API session remains active | Flag residual session and remediate |
| 20 | Ownerless service account | Triage owner; do not assume valid access |
| 21 | Multi-tenant items, owner holds tenant-a only | Cannot view/decide tenant-b |
| 22 | Bulk review contains one SoD-conflicting item | That item cannot receive KEEP |
| 23 | Delegation revoked while reviewer has UI open | Recheck authority, DENY |
| 24 | Network drops during reassignment write | No split/lost assignment or audit |
| 25 | New reviewer uses link forwarded from old reviewer | Re-authenticate and verify permissions |
| 26 | Resource deleted mid-campaign | Reconcile, never re-provision role |
| 27 | Admin JIT privilege expired yet session lingers | Session policy continues handling; KEEP insufficient |
| 28 | Policy requires dual review yet only substitute manager completes | Do not close item missing owner/security review |

### 32.1. End-to-End Test Sequence

~~~text
HRIS/resource registry transition
  -> candidate reviewer resolution
  -> authority/SoD validation
  -> assignment version transition + audit
  -> old reviewer API decision rejected
  -> new reviewer authenticated decision
  -> remediation task (if REVOKE/MODIFY)
  -> SCIM/API/PAM/cloud target
  -> observed entitlements and sessions
  -> reconciliation evidence
~~~

Seeing the UI swap reviewer A to B **does not prove** reviewer A lost decision capability or that REVOKE executed at the target.

## 33. Design and Operational Checklist

| Question | Evidence |
| --- | --- |
| Are primary, substitute, delegate, and fallback reviewers distinct? | Clear policy/RACI and UI roles |
| Are manager and resource-owner sources trustworthy? | HRIS/registry version |
| Is reviewer eligibility evaluated per item type? | Resource/action/tenant/risk policy |
| Is the new reviewer ACTIVE and not security-blocked? | Current identity validation |
| Are SoD/self-review checked via unified identity ID? | Negative tests, identity linking |
| Are delegation scope and term bounded? | Delegation record |
| Are delegates prevented from unauthorized re-delegation? | Chain/cycle validation |
| Does reviewer replacement stay within permitted items/tenants? | Assignment filtering |
| Are unresolved owners escalated rather than auto-KEEP? | Escalation/exception |
| Does `assignmentVersion` increment on transfer? | Atomic state transition |
| Are old reviewers blocked from deciding post-transfer? | Backend PEP tests |
| Is history A→B→C and rationale preserved? | Immutable event log |
| Are overdue/reassignment deadline policies defined? | SLA/campaign routing |
| Are infinite deadline extensions via reassignment blocked? | Audit and caps |
| Is viewing metadata separated from reading raw data? | Least privilege for review UI |
| Are campaign snapshots separated from current state? | Source timestamps/current readback |
| Do beneficiary Mover/Leaver events trigger revalidation? | JML workflows |
| Do service account privileges have workload owners? | Non-human inventory |
| Do privileged rights require independent reviewers? | PAM/SoD controls |
| Do policy engine and PEP check reviewer on every decision? | Decision API authorization |
| Are concurrent decisions and replays prevented? | Versions, idempotency, transactions |
| Is there an appeal/re-review workflow for decisions? | Governance state and audit |
| Does REVOKE drive remediation, not just a status flip? | Connector tasks, target readback |
| Are residual tokens/sessions checked post-revoke? | Effective access checks |
| Are reason, actor, owner source, and policy version logged? | Audit fields |
| Are PII and secrets protected in review evidence? | RBAC/retention/redaction |
| Are campaigns prevented from auto-certifying missing reviewers? | Negative tests |
| Are exceptions and residual access reported? | KPI dashboard, owners |

## 34. Common Misconceptions

1. **“An alternate reviewer is anyone in the IAM team.”** Must hold authority on the item.
2. **“Changing reviewer transfers resource ownership.”** Assignment and ownership differ.
3. **“A forwarded email is enough for someone else to review.”** API must authenticate and authorize the current actor.
4. **“The new manager is always the new resource owner.”** Two distinct relationships.
5. **“Being in the same reviewer group grants visibility across all tenants.”** Scope must be checked per item.
6. **“If the reviewer is away, auto-KEEP all items to meet SLA.”** Timeout never self-certifies.
7. **“The old reviewer can decide while the UI stays open.”** Must recheck assignment version.
8. **“Reviewers just click KEEP without knowing the resource.”** Trustworthy metadata is mandatory.
9. **“Privilege holders can self-certify.”** SoD may forbid self-review.
10. **“Delegates can re-delegate indefinitely.”** Policy limits and cycle checks required.
11. **“Reassigning one item grants the reviewer rights to all items.”** Only the assigned scope.
12. **“KEEP grants new access.”** Recertification evaluates existing access, never auto-provisioning.
13. **“REVOKE means access is gone.”** Must check connectors, targets, and sessions.
14. **“SCIM success means effective access is blocked.”** Local roles/tokens may linger.
15. **“New policy automatically invalidates old tokens.”** Tokens/sessions have separate mechanisms.
16. **“A service account without a reviewer just keeps its rights.”** Requires owner/triage.
17. **“Overwrite historical actor when switching reviewers to keep things tidy.”** Loses accountability.
18. **“Every item gets the same fresh deadline after reassignment.”** SLAs follow policy/risk.
19. **“A cloud admin reviewer can substitute for a data classification reviewer.”** Expertise and authority differ.
20. **“100% decisions in a campaign means 100% safe access.”** Requires remediation/reconciliation.

## 35. Self-Assessment Questions

1. Who is an alternate reviewer and how do they differ from a primary reviewer?
2. How does temporary delegation differ from formal reassignment?
3. Why can manager approval and resource-owner review not always substitute for each other?
4. Why must a Leaver reviewer be blocked at the decision API, not just by disabling email?
5. A user wants to pick a coworker to review their own admin rights. What are the risks?
6. Which fields matter when verifying reviewer authority on a review item?
7. Why is an owner-registry snapshot insufficient when owners change mid-campaign?
8. An item is marked REVOKE yet SCIM times out: what status should be recorded?
9. How does `identityId`-based SoD catch self-review when one person holds two accounts?
10. Why must unreviewed items past deadline never auto-KEEP?
11. Which independent reviewers/roles does a cloud admin privilege need per risk?
12. If a delegate expires while the UI is open, what must the backend do?
13. Why should a new reviewer not automatically gain read access to underlying resource data?
14. How does `assignmentVersion` resolve races between two reviewers?
15. Attribute decisions to the original actor or the substitute? What must be logged for both?
16. Beneficiary Moved out of old unit yet snapshot keeps the role: can KEEP re-grant it?
17. How do you handle an orphaned service principal while protecting production continuity?
18. How do `review.decision` and `review.reassign` permissions differ?
19. How do you enforce cross-tenant boundaries when a substitute owns only `tenant-a`?
20. An item requires manager review and security review: does substituting the manager satisfy both?
21. Why is a KEEP decision made validly before Leaver kept in the audit?
22. Which workflow must appeals of REVOKE decisions use to prevent approval shopping?
23. Name at least five fields needed in a reviewer reassignment audit event.
24. Which KPIs measure alternate reviewer quality rather than decision count alone?
25. Name three negative tests covering reassignment, self-review, and stale tokens.

## 36. Key Takeaways

An **alternate reviewer** in **Access recertification** is a person or group designated to **evaluate existing access in place of the primary reviewer when the original reviewer is unavailable, loses authority, or has a conflict**. Replacement is valid only with **trusted owner/manager sources, ACTIVE reviewer identity, matching resource/tenant/entitlement authority, zero SoD conflict, active delegation validity, and clear assignment auditing**. Separate **original reviewer, current assignee, actual decision maker, and accountable resource owner**, protecting all changes with **`assignmentVersion`, backend authorization checks, and immutable history**.

Within **Joiner–Mover–Leaver** IAM, **HRIS/identity registries** establish reviewer and holder lifecycles; **IdP/SSO** authenticates reviewers; **IGA/RBAC/ABAC/PBAC** enforce authority and orchestrate campaigns; **SCIM/API/PAM** execute revocations; **PEPs** block unauthorized decisions or access; and **reconciliation/auditing** verify actual outcomes. **Replacing a reviewer never extends an entitlement, KEEP never re-grants removed rights, and REVOKE never proves the target blocked access.** Sound design prevents **self-certification, post-Mover/Leaver decisions by old reviewers, cross-tenant review leaks, timeout auto-approvals, replays, and residual access**.
