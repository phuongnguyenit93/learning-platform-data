# Periodic Recertification

## 1. Previously approved permissions can become inappropriate

An employee is granted project admin access when a project begins. Six months later, the project moves to another team, yet the permission remains. The initial approval may have been completely valid; the problem is that the basis for keeping the permission changed without the system handling it.

**Periodic recertification** in identity governance is the cyclical re-confirmation that existing accounts, permissions, or access assignments still have a valid justification and comply with current policy. This process is usually organized as review cycles, also called access reviews or *access review campaigns*.

Permission recertification is not re-verifying identity documents, renewing digital certificates, or refreshing tokens. The central question is: **does this subject still need this permission, under its current scope and conditions?**

Outcomes may be retaining access, revoking access, adjusting scope, or transitioning to a managed exception. A meaningful recertification cycle must track decisions through to execution; collecting enough signatures or responses alone does not prove permissions were properly remediated.

## 2. Role in the IAM lifecycle

Provisioning grants accounts and permissions per authorized decisions. Deprovisioning executes revocation when access conditions end. Periodic recertification adds a mechanism to catch permissions that became inappropriate yet went unhandled by other lifecycle flows.

For example, a review cycle can uncover permissions granted directly outside IAM, service accounts lacking owners, memberships from ended projects, or special privileges missing expiration dates.

| Activity | What triggers it? | Key question or outcome |
|---|---|---|
| Initial access approval | A new access need | Should permissions be granted per current need and policy? |
| Lifecycle event adjustments | Team transfer, termination, contract end, or similar change | Which permissions must change immediately upon the event? |
| Periodic recertification | Cadence and scope defined by the organization | Should remaining existing permissions continue to be kept? |
| Technical reconciliation | Comparing desired state with target state | Were decisions executed correctly; are any permissions out-of-band? |
| Runtime access checks | Request to a resource | Is the subject allowed to perform this action right now? |

These activities complement one another. One should not wait until the next review cycle to handle a terminated employee or expired permission. Conversely, strong event-driven revocation does not eliminate the need to find stale access, missed accounts, and drift lacking corresponding events.

## 3. Defining review objects and scope

### 3.1. Do not review only account lists

An account still being needed does not mean every permission on that account is needed. A user may need to keep using an application while no longer needing permission to export all data.

Review targets can include:

- Accounts in an application or tenant.
- Group or role memberships.
- An entitlement—a managed permission unit at the target.
- Permissions on specific resources, such as admin rights on one project.
- Permissions eligible for on-demand activation, even if currently inactive.
- Service or workload identities, along with owners and related permissions.

Scope must state whether it examines granted permissions, activatable permissions, or effective access capabilities. If a tool only collects direct memberships, it should not report that all effective user permissions were reviewed.

### 3.2. Describing a review item accurately

A review item should identify at least the subject, target account, permission, resource or scope, and relevant grant source. Tenant must be shown whenever identifier collisions across tenants are possible.

Example:

```text
Subject: employee subject-1042
Account: tenant-A / reporting-app / account-803
Permission: report.export
Scope: project-example
Grant source: membership in group reporting-project-example
Observation timestamp: T0
```

Usernames or display emails should not be the sole keys for executing decisions. Those values can change or be reassigned to someone else. Stable mappings to the right subject and scoped account are required.

### 3.3. Inherited permissions need explanation

A permission can come from multiple groups, roles, or direct grants. If a reviewer chooses to drop one membership while the permission persists via another path, the goal of revoking effective access may remain unmet.

Therefore, interfaces and remediation tasks must specify which grant path a decision targets. To eliminate access entirely, evaluate all relevant grant paths. To remove only one grant source, do not arbitrarily strip other permissions outside the decision.

## 4. Choosing cadence based on risk and operational capacity

No single cadence fits every permission. Organizations must set frequency based on resource sensitivity, permission impact, duty turnover speed, event-driven revocation capability, and requirements defined for that scope.

Critical environment admin rights may be reviewed more frequently than ordinary internal document read access. Intervals like monthly, quarterly, or annually are illustrative options; no single timeframe should be treated as a universal rule for all organizations.

Three milestones must be designed:

1. Cycle cadence to launch the next review.
2. Deadline for assignees to submit decisions.
3. Deadline to execute and verify decisions requiring permission changes.

A program launching on schedule while leaving revocation tasks open for weeks still leaves a control gap. Conversely, running campaigns too frequently where each person faces thousands of contextless items increases rubber-stamp retention.

Periodic cycles also do not replace expiration dates on temporary access. Permissions approved until a specific timestamp must be handled upon expiration; never auto-extend merely because the review cycle has not arrived yet.

## 5. Providing sufficient data to decide

Reviewers need to understand permission meaning and the subject's current circumstances. A technical group name like `APP-RPT-EXT-02` is insufficient to decide whether that permission should be kept.

| Information group | Example | Value to decision-making |
|---|---|---|
| Identity and lifecycle | Active status, work team, current manager | Confirm subject and working relationship remain valid |
| Permission meaning | Allowed actions, data types, resource scope | Understand actual capabilities and impact |
| Grant basis | Business reason, original request, approver, duration | Compare old justification against current need |
| Grant source and links | Groups, roles, direct grants, inheritance | Understand impact of keeping or revoking |
| Usage signals | Observed uses, log sources, covered time window | Supplement evidence of need and activity |
| Risk and exceptions | Privileges, SoD conflicts, expiring exceptions | Recognize items needing closer scrutiny |
| Data quality | Sync timestamp, missing logs, uncertain mappings | Avoid decisions based on misunderstood data |

No observed usage does not definitely mean access is unneeded. Permissions may serve seasonal work, period-end processes, or emergencies. Conversely, observed usage does not prove the usage was appropriate.

If usage data is missing, indicate "no observation evidence available" rather than labeling it "unused." Automated keep recommendations or risk scores can help prioritize, provided their underlying data and limits are clear.

## 6. Selecting the right reviewers

Direct managers typically understand employees' tasks. Application or data owners understand permission meaning and sensitivity. Service owners understand why a workload needs access. A single role does not always hold enough information to decide every item.

Reviews may assign one or multiple tiers based on risk and defined accountability. With multiple tiers, define how outcomes combine and how disagreements resolve; do not default to "retain always overrides revoke."

Key requirements include:

- Reviewers hold authority over the right resources and scope.
- Self-certification of one's own permissions is controlled per separation of duties policy.
- Departed, transferred, or de-authorized reviewers are properly replaced.
- Delegation has scope, duration, and history; never becomes dumping tasks onto arbitrary accounts.
- Items lacking accountable owners are escalated for handling, not defaulted to retain.

Account holders may supply justification or confirm details. However, self-attestation by beneficiaries does not replace independent decisions if policy requires another party to approve.

## 7. Workflow from launch to campaign closure

```mermaid
flowchart TD
    A[Select scope, schedule, and handling policy] --> B[Collect permissions and record data cutoff]
    B --> C[Validate data and assign reviewers]
    C --> D[Evaluate each item]
    D --> E{Sufficient basis to decide?}
    E -->|Not yet| F[Supplement info or escalate]
    F --> D
    E -->|Yes| G[Record decision and conditions]
    G --> H[Execute changes if needed]
    H --> I[Reconcile outcomes and handle errors]
    I --> J[Finalize evidence and remaining open items]
```

### 7.1. Preparing and locking the data cutoff

Define target systems, permission types, covered populations, exclusions, and data collection timestamps. A snapshot at cutoff `T0` establishes exactly what reviewers saw.

Snapshots do not freeze permissions in live systems. While a campaign runs, users may switch groups or permissions may be revoked and re-granted under new requests. Store identifiers, versions, or change markers sufficient to distinguish old items from current state.

Missing connectors, missing read privileges, or faulty mappings are coverage issues. Remediate or disclose unreviewed portions rather than quietly omitting them from reports and claiming full scope completion.

### 7.2. Recording justified decisions

The labels below illustrate a decision model, not a mandatory state set across all products:

| Decision | Meaning | Next action |
|---|---|---|
| Retain access | Current need and conditions remain appropriate | Save basis, conditions, and next review point per policy |
| Revoke | Basis to continue reviewed permission no longer exists | Create properly scoped revocation task and verify result |
| Modify | Only part of scope or duration remains needed | Define specific change then execute per authorized workflow |
| Need more info | Insufficient basis to decide | Route to handler or request info; do not mark recertified |
| Request exception | Need diverges from standard rules yet warrants separate review | Route to exception workflow; do not auto-approve |

Retaining access in a campaign does not create a new permission or extend an already-expired one. Expanding permissions or extending beyond current policy requires going through the appropriate authorized workflow.

### 7.3. Handling non-response

Campaign policy must define reminders, escalations, deadlines, and handling when no decision arrives. Silence is not evidence that access remains needed.

Depending on permission type and risk level, policy may require revocation, temporary suspension, or escalation to an authorized party for resolution. If temporary continuation is allowed, it must be an explicit decision with an accountable owner and conditions. Do not blindly apply bulk auto-revocation outside policy scope, especially for identities running critical operations.

Overdue pending items must stay tracked. Do not flip them to "approved" merely to hit completion targets.

## 8. Decision and execution are two separate states

A reviewer may decide to revoke today while the connector only succeeds tomorrow. During that window, the permission may remain active.

Separate at least decision state from remediation state. Illustrative example:

```yaml
campaignId: review-example
itemId: review-item-42
subjectId: subject-1042
targetAccountId: reporting-account-803
entitlement: report.export
scope: project-example
grantReference: grant-219
decision:
  outcome: REVOKE
  reason: Report export duties ended
  reviewerId: reviewer-17
remediation:
  state: PENDING
  targetConfirmed: false
```

This record does not yet indicate completed revocation. Real implementations must add timestamps, tenant IDs, relevant versions, and outcome evidence. This is an explanatory example, not a protocol schema.

Before applying a decision from an old snapshot, check current state. If the old permission was removed and a new one granted under another justification, never blindly apply the old decision to revoke the new permission. Nor auto-keep the new permission just because the old one was recertified.

When execution fails, distinguish transient errors, bad mappings, missing connector permissions, and target-side changes. Tasks need retries or escalation with owners, deadlines, and evidence. Creating a ticket or receiving an initial success response code does not always prove the change took effect.

Reconciliation must verify the intended target: removing one grant source vs. terminating access capability completely. If the goal is blocking access capability, check other grant paths plus session, token, or cache effects per system design. Never equate deleting membership with immediately rejecting all prior requests.

## 9. Example of a recertification cycle

A reporting application locks 120 permission items within campaign scope. Reviewers receive permission descriptions, grant justifications, grant sources, and each subject's current duties.

After the first evaluation pass:

- 100 items are retained with proper justification.
- 12 items are decided for revocation.
- 8 items lack info and require clarification from the application owner.

At this point, one cannot report all 120 items are recertified. Eight items lack final decisions. Meanwhile, the 12 items marked for revocation require separate tracking through to execution results.

Suppose the system verifies 10 successful revocations while 2 fail due to connector errors. Reports must surface 2 open remediation items, even though reviewers completed their decisions on them.

One of the 8 items lacking info belongs to a service account without a clear owner. Operations must identify dependent applications, accountable owners, and needs before deciding per policy. One cannot treat this account as valid just because "it seems to be running," nor arbitrarily delete it without assessing impact and authority.

If an employee among the 100 retained items resigns mid-campaign, the termination event must be handled per access lifecycle policy. Prior retain decisions are no reason to delay revocation until the next cycle.

Campaigns may close only under defined rules. If workflows allow moving remaining remediation into separate tracking records, explicitly list those items, owners, and residual risks; do not label incomplete work as remediated.

## 10. Combating mechanical rubber-stamp retention

When reviewers receive too many items lacking descriptions, they tend to keep everything just to finish the queue. This is a control design problem, not merely reviewer attitude.

Improvements include scoping by application or responsibility, presenting permissions in business terms, prioritizing high-impact rights, and highlighting deltas since the prior cycle. Bulk actions must preserve scope comprehension and per-item decision traceability.

Automated keep recommendations require basis and limits. If automated policy decisions apply to certain permissions, record which mechanism, policy version, and data decided—rather than presenting it as direct human review.

A signal warranting inspection is near-100% retention paired with very short review times and context-poor data. However, that metric alone does not prove wrongdoing; inspect actual scope and decision quality.

## 11. Evidence and measuring effectiveness

Campaign evidence must enable reconstructing chosen scope, data seen by reviewers, authorized decision-makers, justifications, post-decision edits, and execution outcomes.

Protect decision history and evidence from unauthorized changes, restrict access to sensitive data, and retain per defined policy. Do not copy passwords, tokens, or credential secrets into review records.

Useful metrics include:

| Metric | What needs clear definition |
|---|---|
| Coverage | What population needed review; which systems, accounts, or permission types failed collection |
| Completed decision rate | Which items have final decisions; do not bundle need-more-info items into approved |
| Verified change rate | Which decisions required changes and how many have execution evidence |
| Revocation latency | Measured from which decision or effective mark to which confirmation mark |
| Overdue items and exceptions | Backlog age, risk level, owner, and remediation deadline |
| Mapping and owner quality | How many accounts or permissions lack identifiers, descriptions, or proper owners |

Do not mandate a fixed percentage of revocations per cycle. The goal is permissions fitting business need, not generating revocations to look good on reports. A high completion rate also means little if hard-to-observe permissions were quietly dropped from the denominator.

## 12. Key takeaways

Periodic recertification re-validates the justification for retaining permissions on a recurring schedule. A past approval does not guarantee permissions stay appropriate when duties, owners, resources, or policies change.

Effective execution requires clear scope, sufficiently fresh data, authorized reviewers, and tracking decisions through to execution. Retaining access, deciding to revoke, and confirming revocation are distinct outcomes. Periodic recertification must work alongside event-driven revocation and technical reconciliation to govern both legacy access and changes occurring between cycles.
