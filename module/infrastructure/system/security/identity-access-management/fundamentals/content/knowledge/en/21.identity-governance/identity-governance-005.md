# Access Certification

## 1. What is access certification?

**Access certification** is the accountable confirmation process verifying that existing access permissions remain necessary, appropriate for current job duties, and compliant with organizational policy. Authorized personnel examine evidence and decide whether to retain, revoke, modify, or handle access under a managed exception.

In identity governance, the question is not just "who has what access?" but also:

- What business need does that permission serve at the present time?
- Who is accountable for confirming the need and understanding the permission's impact?
- Through which grant path did the user receive the permission?
- If the permission is no longer appropriate, who executes revocation and what is the completion evidence?
- When information is insufficient, to whom is the issue routed and by when must it be resolved?

For example, an employee was granted refund approval access while participating in a six-month project. The project ended, yet the permission remained. Logging in with MFA and using SSO does not automatically detect that the business need has expired. Access certification provides a checkpoint to review and remediate this type of lingering permission.

It is a governance activity over existing access, tied to the principle of least privilege and the identity lifecycle. It does not replace initial provisioning controls, updating permissions on job transfers, or immediate revocation upon termination.

## 2. Distinguishing review, attestation, and certification

Products may use different terminology, but functionally they can be distinguished as follows:

| Concept | Focus | Required outcome |
|---|---|---|
| Access review | Examining permissions alongside relevant context | Assessment of permission appropriateness |
| Attestation | An accountable person issuing a confirmation | Confirmer, timestamp, subject, and confirmed content |
| Access certification | Organizing review, decision, remediation, and evidence retention | Accountable decision with execution outcome and remaining open issues |
| Access request approval | Deciding before granting or modifying permissions | Allow or deny a new request |
| Access audit | Assessing evidence on control design or operation | Findings, observations, and remediation requirements if any |

Clicking "certify" once must not be mistaken for proof that the target system changed. That is only evidence of the reviewer's decision.

Similarly, a campaign completion report does not by itself prove every permission is appropriate. Quality also depends on data completeness, reviewer competence, exception handling, and the ability to execute decisions.

In this article, "certification" means confirming the appropriateness of access permissions. It is unrelated to issuing digital certificates for the TLS protocol or certificate-based authentication.

## 3. The certified unit must be sufficiently specific

A review item should not contain only an employee name and application name. One must know the exact permission, the exact scope, and the grant path.

A conceptual model may include:

```text
Source identity
    → Account on target system
    → Grant path
    → Permission or role
    → Resource and impact scope
    → Conditions, duration, and related policies
```

Example:

```text
Identity: employee-284
Target account: account-762
Application: refund management system
Permission: refund-approve
Scope: Southern business unit
Grant source: group refund-supervisors
Group assignment source: role business-role-17
Validity: no expiration date set
```

The `refund-approve` permission in one business unit is not necessarily equivalent to the same-named permission across the entire organization. Identical display names also do not prove two permissions are the same.

### Assigned access and effective access

**Assigned access** comprises relationships visible in governance data: group memberships, assigned roles, or direct permissions.

**Effective access** is actual access capability after factoring in inheritance paths, nested groups, resource scopes, policy conditions, and application enforcement mechanics.

A person can receive the same permission via multiple paths:

```text
User → Finance group → ReportReader role
User → Project-A group → ReportReader role
User → direct assignment of ReportReader role
```

Removing one grant path does not guarantee loss of access if the remaining two paths still exist. Therefore, reports must clearly state whether they are certifying an assignment relationship, a business role, or effective access capability.

With attribute-based policies, permissions can vary by attributes and context. Do not present a static group list as complete actual permissions if the system also enforces other conditions. Observable scope and data limitations must be stated clearly.

### Non-human identities

Service accounts and workload identities also require an accountable owner or sponsor. Information for review typically includes purpose, consuming application, environment, granted permissions, and expected lifecycle.

The lack of an HR manager for a service account is no reason to exclude it from governance. On the contrary, an unowned account is a finding requiring remediation. Nor should workload accounts be disabled en masse merely because no interactive logins appear.

## 4. Input data determines campaign quality

Reviewers can make good decisions only when data is clear and sufficiently fresh.

| Information group | Purpose |
|---|---|
| Identity and lifecycle status | Know whether the subject is active, transferring roles, suspended, or terminated |
| Target account and identity linkage | Avoid certifying the wrong account or wrong person |
| Job role, department, and manager | Understand current needs |
| Permission description and resource scope | Understand actions allowed by the permission |
| Grant source and inheritance path | Know where to make changes for decisions to take effect |
| Approval source and grant justification | Compare original need with current circumstances |
| Permission or exception expiration | Detect permissions whose conditions have expired |
| Usage data and observation limits | Supplement evidence of need; does not replace business evaluation |
| Risk, separation of duties conflicts, and sensitivity | Prioritize appropriate depth of review |

If a permission name is a cryptic code like `APP_ROLE_019`, business translation and impact descriptions are needed. Managers cannot meaningfully certify if shown only a list of technical codes.

### Checking completeness before opening a campaign

One must know which systems were collected, which sources are missing, when the last sync occurred, and whether connector errors exist.

A source returning zero permissions due to lost read privileges does not mean users have no permissions. Likewise, a user absent from a failed sync result does not mean they left the company.

Items missing critical data must be supplemented, routed to owners, or marked insufficient to conclude. Do not convert them into "retain access" just to raise completion rates.

### Using usage data

"No usage observed during the window" is a signal to inquire further, not definitive proof the permission is useless. The permission may serve quarterly tasks, emergency response, or an automated task outside the log sources being viewed.

Conversely, frequently used permissions may still be unauthorized or past valid need. Usage activity describes behavior; it does not create authority.

## 5. Who has authority to certify?

Assigning the right person matters more than the number of items reviewed.

| Role | Typical responsibilities |
|---|---|
| Direct manager | Confirm personnel, duties, and team member needs |
| Application or resource owner | Explain permission meaning, scope, and impact in target system |
| Business role owner | Confirm role composition remains appropriate for job functions |
| Permission or data owner | Evaluate access conditions for sensitive resources under their ownership |
| IAM/IGA team | Prepare data, coordinate campaigns, track and execute authorized changes |
| Security or control team | Assist in evaluating risks, conflicts, and exceptions |
| Workload identity sponsor | Confirm operational purpose, consuming systems, and workload permission needs |

Sensitive permissions may require multiple perspectives. The manager knows what work the employee performs; the application owner knows what the permission actually allows. Policy may require both to review or route items to the appropriate party.

### Conflicts of interest and delegation

Rules are needed regarding self-certification of one's own permissions, reviewing permissions of conflicted parties, and delegates when reviewers are absent.

If delegation is allowed, define scope, duration, delegate, and delegation audit trail. Reassigning a reviewer must not erase decision history.

Merely assigning an item to a reviewer does not prove that person understands the permission or has authority to accept exceptions. Orchestration systems must support reassignment and escalation along proper accountability lines.

## 6. Designing an access certification campaign

A campaign should be defined before sending notifications to reviewers.

### Scope and timing

Scope can be organized by application, department, identity type, role, or sensitivity level. Exclusions and their reasons must also be specified, avoiding the impression that a campaign covers all of IAM when only selected applications were collected.

Reviews can be scheduled or triggered by events:

- Department transfer or job function change.
- Manager or application owner change.
- Project or contract end.
- Detection of sensitive permissions assigned out-of-band.
- Major changes in business roles or permission structures.

Frequency must follow organizational risk and policy. Privileged access, sensitive resources, and standard access do not necessarily share the same cadence. A periodic review schedule is no reason to delay mandatory revocation upon termination.

### Configuration decisions to clarify

Before starting, define:

1. Authoritative data sources and snapshot cutoff.
2. Review unit and how multiple grant paths are handled.
3. Primary reviewer, delegates, and escalation paths.
4. Allowed decision types and mandatory evidence.
5. Decision deadline and post-decision remediation deadline.
6. Rules for non-response or missing data.
7. Exception criteria and authorized acceptors.
8. How changes occurring during the campaign are handled.
9. Campaign closure criteria and evidence retention.

Decision deadlines differ from execution deadlines. A reviewer may decide to revoke today while the connector has not yet removed the permission. Campaigns must surface both milestones.

### Snapshots and ongoing changes

A snapshot fixes the data presented for review and proves what the reviewer saw. Yet IAM data does not stop changing during a campaign.

A mechanism is needed to detect changed items: users leaving, roles redefined, grant paths replaced, or new permissions granted post-snapshot.

Options include routing changed items to supplemental review, requiring reviewer re-confirmation, or marking old decisions superseded. The chosen approach must be clear upfront and match risk levels.

Never blindly apply a decision from an old snapshot onto a different permission relationship at execution time.

## 7. What must reviewers decide?

A meaningful decision binds to the right subject, right permission, right scope, and justification.

| Decision | Meaning | Follow-up work |
|---|---|---|
| Retain access | Current need aligns with policy | Record confirmation, required justification, and next review point |
| Revoke | Permission is no longer needed or appropriate | Create revocation action and verify at execution source |
| Modify | Only part of the permission or a narrower scope is needed | Translate into concrete change, assess risk, and verify outcome |
| Request exception | Reason exists to continue access outside standard rules | Obtain proper authority; restrict scope and duration |
| Need info / reassign | Reviewer lacks data or authority | Keep item open; assign owner and deadline |

These decision names are an illustrative model, not fixed states across all tools.

### Retain access

"Still an employee" is insufficient to retain every permission. The link between current duties and the actions permitted by the entitlement must be confirmed.

A good justification could be: "Needs view access to summary reports for unit A to perform monthly reconciliation; does not need data edit permission." This justification is clearer than "needed for work" because it describes purpose and limits.

### Revoke or modify

Decisions must be specific enough to execute. "Reduce permissions on this account" fails to indicate which role to remove, which permission to keep, and whether to change at the group or direct assignment level.

Adjusting from an admin role to a read-only role may require changing multiple relationships. Execution order must weigh over-privilege risk and business disruption, rather than automatically adding all new permissions first and only later reviewing old ones.

### Non-response

Non-response is not proof of approval. Handling mechanisms may include reminders, escalation, fallback assignees, keeping items open, or executing a pre-approved default action.

No single default is safe for all subjects. Retaining privileges indefinitely prolongs risk; automatically revoking a critical workload account without impact assessment can cause outages. Policy must define actions, accountability, and appropriate controls before the campaign starts.

### Preventing unjustified bulk approvals

Bulk-approve features save clicks but can lead to "rubber stamping": reviewers confirming an entire list without understanding individual permissions.

Mitigations include grouping permissions with clear business meaning, highlighting sensitive permissions and recent changes, requiring justifications where needed, and routing technical permissions to application owners. The goal is improving decision quality, not merely reducing click counts.

## 8. Exceptions must have a lifecycle

An exception is a conditional acceptance of a situation, not a way to rename inappropriate access as "certified."

An exception must capture at least:

```text
Subject and permission: who, which permission, which resource
Unmet standard condition: what differs from policy
Business justification: why standard compliance is not yet possible
Authorized acceptor: who is accountable
Risk mitigation measures: what is applied and who checks
Start date, expiration date: effective until when
Exit plan: how access will be revoked or transitioned to standard approach
Evidence and history: what information the decision relied upon
```

For example, a transferring specialist still needs support access to an old project during handover. The exception may restrict resources, forbid approval actions, and set an explicit end date.

When an exception expires, the system must execute termination or escalate per workflow. Renewal must be a new decision with appropriate justification and authority, not automatically extended just because the previous campaign retained access.

Reviewers may certify only within their authority. If a manager lacks authority to accept the risk of a certain privilege, the exception decision must be routed to the proper party.

## 9. From decision to execution: the often-missed part

The control flow must be connected end-to-end:

```text
Collect and correlate
    → Review
    → Authorized decision
    → Generate change action
    → Execute at authoritative source
    → Read back and reconcile
    → Store evidence, close item
```

Marking "revoke" in an IGA tool does not automatically delete the permission at the application. The operation must pass through connectors, directory groups, roles, or manual tasks by application owners.

### Revoking at the right source

If a group is provisioned by a business role, removing group membership directly may have only temporary effect. The next sync cycle may re-add the user because the business role still requires that group.

The real controlling source must be identified:

- Direct assignment: remove the specific assignment relationship.
- Managed group: modify group membership at the authoritative source.
- Business role: adjust role assignment or role composition under proper authority.
- Automated rules: adjust eligibility conditions or handle via managed exceptions.
- Multiple grant paths: address all paths causing inappropriate access to remain effective.

Revoking one relationship is no reason to edit a shared role definition used by everyone. If a flawed role design is found, open a separate change request and evaluate impact on other members.

### Verifying post-conditions

After execution, read back state at the authoritative source and compare with the decision. If observation only proves a group relationship was removed, evidence should state exactly that.

Active access may still be affected by sessions, tokens, caches, or application sync mechanics. For sensitive permissions, evaluate whether the decision also requires terminating sessions or handling other access methods within policy scope.

Do not describe access as "completely removed" if evidence only shows "one role assignment row was deleted."

### Errors or indeterminate outcomes

If a revocation command times out, it is uncertain whether the permission was removed. Inspect the target, use idempotent operations where appropriate, and track the action until the outcome is verified.

Failed revocation items need an owner, priority, and escalation path. Do not flip them back to "retain" to tidy up a dashboard. A campaign may finish its decision phase while leaving open remediation work; reports must reflect this distinction.

## 10. Example: reviewing permissions after department transfer

Minh transferred from payment operations to analytics. The payment system certification campaign records the following items:

| Item | Status and evidence | Decision |
|---|---|---|
| View summary reports | Fits analytics job duties, right unit scope | Retain |
| Create payment orders | No longer part of current tasks | Revoke |
| Approve payments | Persists via old project group and one direct assignment | Revoke all relevant grant paths |
| Administer connector configuration | Reviewer does not understand meaning; permission description missing | Route to application owner; unconcluded |
| Read legacy project handover data | Limited need until handover completion date | Request time-bound exception under proper authority |

The manager confirms current job duties. The application owner explains technical permissions and checks grant paths. The IAM team coordinates revocation actions per decision.

During execution, the connector removes the direct payment-approval assignment but errors when removing Minh from the old project group. Status at this moment is:

```text
Revocation decision: recorded
Direct assignment: deleted and read back successfully
Project group grant path: not yet completed
Payment approval capability: still exists via group
Review item: remediation incomplete
```

Once the connector recovers, the group is updated at its authoritative source, readback confirms Minh is no longer in the group, and checks show no remaining relevant grant paths within collection scope.

During processing, if Minh leaves the company, the new lifecycle event must take priority per revocation policy. Do not wait for the campaign to end, nor reapply prior retain decisions based on outdated employment status.

This example shows a single certification can encompass independent parts: need confirmation, resolving missing info, exception decisions, and execution verification. A single "approved" column cannot adequately describe them.

## 11. What must evidence and reporting answer?

Evidence must enable reconstructing a specific decision, not merely proving who logged into the review tool.

A record may link the following information:

```text
campaignId: cert-2026-project-close
reviewItemId: item-1842
subjectId: employee-284
targetAccountId: account-762
entitlementId: payment-approve
resourceScope: business-unit-south
assignmentPathId: path-92
snapshotRevision: snapshot-37
reviewerId: reviewer-51
decision: REVOKE
decisionReason: No longer part of duties after department transfer
remediationId: remediation-620
remediationState: VERIFIED
verificationEvidenceId: evidence-310
```

This is a conceptual data example, not a schema for a specific tool. Real implementations need timestamps, versions, history, and system-appropriate identifiers.

Evidence groups to distinguish:

- **Scope evidence:** which sources, accounts, and permissions were included in the campaign.
- **Decision evidence:** what data the reviewer saw, what they decided, when, and under what authority.
- **Execution evidence:** which action was sent, the outcome, and which object changed.
- **Verification evidence:** which state was re-observed, at which source, and at what time.
- **Exception or backlog evidence:** what was not achieved, who owns it, and remediation deadlines.

Do not store passwords, tokens, secret keys, or unnecessary sensitive payloads in records. Entitlement data can reveal system architecture and HR information, so restrict readers, protect change history, and apply policy-appropriate retention periods.

An accurate report should separate "decided," "change sent," and "change verified." If items still lack sufficient data or have active exceptions, show them rather than hiding them inside an overall completion rate.

## 12. Measuring effectiveness instead of just counting approvals

High reviewer response rates help track progress but do not adequately reflect control effectiveness.

| Metric | Meaning and limitation |
|---|---|
| Coverage | To what extent expected accounts, permissions, and sources were collected |
| On-time decision rate | Review processing progress; does not prove quality |
| Verified revocation rate | Extent to which revocation decisions have post-condition evidence |
| Time from decision to verification | Risk window while inappropriate permissions remain active |
| Unowned or undescribed items | Data quality and governance accountability |
| Overdue exceptions | Ability to control exception lifecycles |
| Permissions reappearing post-revocation | Sign of fixing the wrong grant source or conflicting sync mechanisms |
| Decisions returned for lack of basis | Information quality and accuracy of reviewer routing |

Each rate needs an explicit denominator. For example, "verified revocation rate" should be based on valid revocation decisions within defined scope and reporting cutoff, not on the total number of retained items.

If items are added, excluded as out-of-scope, or superseded by lifecycle changes, preserve history to explain variances. Do not shrink the denominator by quietly dropping hard-to-process items.

Do not set quotas like "must revoke a fixed percentage of permissions." A review finding no excess access can still be valuable if data and decisions are trustworthy. Conversely, revoking many permissions while disrupting business or missing critical privileges is not good control.

## 13. Common design mistakes

**Using certification in place of lifecycle workflows:** waiting until quarter-end to revoke terminated accounts. Handle lifecycle events per policy and use certification to catch missed items.

**Routing all permissions to direct managers:** managers understand work duties but may not understand technical permission codes. Provide clear descriptions and involve application owners when needed.

**Certifying once for an entire application:** obscures differences between viewing data, modifying data, and administration. Use granular enough review units for meaningful decisions.

**Treating non-response as approval:** drops confirmation accountability. Require pre-defined overdue policies and escalation paths.

**Using usage history as the sole decision basis:** rarely used permissions are not necessarily excess, and heavily used ones are not necessarily valid. Compare against needs and policy.

**Marking complete when the reviewer selects revoke:** ignores connector failures and multiple grant paths. Track through to verification.

**Deleting at the target while leaving auto-provisioning sources intact:** permissions can return. Fix the right authoritative source and verify after subsequent syncs.

**Exceptions without end dates or owners:** turns temporary permissions into long-lived privileges. Require lifecycle, controls, and explicit renewal decisions.

**Keeping old snapshots without managing changes:** decisions may no longer fit current users or roles. Build discrepancy detection and handling.

**Reporting only a single completion rate:** hides undecided, unexecuted, and unverified items. Present each stage separately alongside open backlogs.

Access certification delivers value when it links accountable people, business needs, actual permissions, and verified actions. A certification reflects what was examined within a specific scope and point in time; maintaining appropriate access also requires ongoing lifecycle workflows, provisioning policies, and reconciliation.
