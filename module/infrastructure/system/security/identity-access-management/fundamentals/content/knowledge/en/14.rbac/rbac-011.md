# Role review — Reviewing roles and access permissions in RBAC

## 1. A once-reasonable role can become too broad

A customer support team uses the `BILLING_SUPPORT` role to view invoice status. Over time, the role gets export permission added for a campaign, refund permission for incident support, and user management permission for a temporary task.

The temporary tasks ended, yet the permissions remained. Several employees who transferred teams also kept the role through an old group.

Looking at the role list, the system seems well organized. Looking at actual capabilities, a support agent can perform actions far beyond their current duties.

**Role review** is the evidence-based process of evaluating whether a role still matches its business function, which capabilities are actually granted through it, which people or workloads still need that role, and what changes must be carried out.

In RBAC, user–role, permission–role, and role hierarchy relationships organize permission management. NIST documentation notes that roles also involve inherited permissions and usage constraints; therefore, reviews cannot look only at role names. [NIST — RBAC FAQ](https://csrc.nist.gov/projects/role-based-access-control/faqs).

This lesson aims to help you organize a review that yields concrete decisions, accountable owners, and evidence that changes took effect.

## 2. Distinguishing three objects to review

### 2.1. Role definition

The question is: **which capabilities should this role contain?**

Examine:

- Business purpose and owner.
- Directly assigned permissions.
- Inherited roles and permissions arriving via inheritance.
- Resource, tenant, environment, or project scopes.
- Usage conditions, time limits, and relationships to conflicting roles.
- Capabilities to administer permissions, delegate, or pivot to other identities.

If a support role holds IAM administration permissions that no longer serve its duty, merely certifying the list of support staff will not fix the excess permissions inside the role.

### 2.2. Role assignment

The question is: **does this subject still need to hold this role in this scope?**

An assignment must be understood completely:

```text
subject + role + scope + grant source + validity conditions
```

For example:

```text
subject: user-lan
role: BILLING_SUPPORT
scope: tenant-acme / production
source: group-customer-support
validity: currently effective
```

Two people holding the same role may need different decisions. Lan still works in support and may continue needing access; Minh transferred to HR and may no longer need that assignment.

### 2.3. Mechanisms creating and maintaining assignments

The question is: **why does the role keep being granted, and are the granting rules still right?**

If a sync job automatically adds all department members to a group, deleting an assignment manually may last only until the next sync run. Review source mappings, membership rules, renewal workflows, and owners of the granting mechanism.

| Review target | Example finding | Direction to address |
| --- | --- | --- |
| Role definition | BILLING_SUPPORT holds unneeded refund rights | Narrow or split the role |
| Assignment | Transferred staff still hold BILLING_SUPPORT | Remove from the right assignment source |
| Granting mechanism | Sync job grants role to staff who left the duty | Fix conditions or source mapping |

A review cycle can cover all three, yet you must identify clearly which decision acts on which target. Removing one person's access and deleting a permission from a shared role have very different blast radii.

Microsoft Entra describes access reviews as a mechanism for reviewing memberships, application access, and role assignments to assess continued retention. This is one platform's implementation example; application-specific role catalogs and business permissions still require separate definition. [Microsoft Learn — What are access reviews?](https://learn.microsoft.com/en-us/entra/id-governance/access-reviews-overview).

## 3. Why do roles drift away from original needs?

### 3.1. Permission creep within a role

A role can have permissions added repeatedly to address short-term needs. Without expiration or follow-up reviews, it gradually turns into a catch-all bundle.

```text
Original role:
  view invoice summary

After campaign:
  + export data

After incident:
  + issue refunds

After admin assistance:
  + assign roles to others
```

No single change was titled "turn support staff into administrators," yet the final capability set approaches administration.

### 3.2. Membership creep on users

Someone receives roles when joining project A, gains roles helping project B, and then gets roles for a new job. If permissions are only added without evaluating old ones, effective permissions grow with career history.

Active HR employment status only answers whether the person is still in the organization. It does not prove every retained assignment is needed.

### 3.3. Hierarchy or composite roles change

A parent role may be modified without any inheriting role changing its name:

```text
BILLING_SUPPORT
       │ inherits
       ▼
LEGACY_BILLING_OPERATIONS
       ├── read invoices
       ├── export
       └── refund
```

A reviewer inspecting only direct permissions of BILLING_SUPPORT can miss export and refund.

### 3.4. Business operations and resources have changed

A group needed read access when the system was small. Later, resources accumulated sensitive data or expanded across multiple tenants. The same old policy now carries higher risk.

Wildcard permissions also need re-examination as APIs or resource collections grow. An expression permitting a whole action group can automatically cover new features under platform semantics.

### 3.5. Ownerless roles

The project ended, the owning team disbanded, or the former approver left the company. The role still exists with members, yet nobody has both accountability and context to explain why it is still needed.

"Unknown owner" is a finding requiring action. It is not proof to automatically rubber-stamp keeping the role.

## 4. Defining scope to avoid reviewing the wrong target

### 4.1. Use stable identifiers

Display names like `Support` are insufficient to distinguish roles across two systems or two tenants. A review unit may require:

```text
systemId
tenantId
roleId
assignmentId
subjectId
sourceId
```

Depending on the model, some fields may sit at the review level rather than per item. What matters is not applying a decision to a different role or assignment sharing the same name.

Renaming a role does not alter its capabilities. Conversely, keeping the same role name does not guarantee its permissions have not changed.

### 4.2. Distinguish granted, activatable, and currently used permissions

Someone who has not activated a privileged role this month may still be eligible to activate it whenever desired. If a review looks only at current sessions, that privileged capability is missed.

A workload with no interactive login sessions can still use credentials or obtain tokens automatically. Therefore, "last interactive login" data cannot represent every identity type.

Define within review scope:

| Information category | Question |
| --- | --- |
| Effective active assignments | Which permissions is the subject currently granted? |
| Activation or acquisition capability | Which extra capabilities can the subject obtain under current mechanisms? |
| Issued sessions, tokens, credentials | Which permissions might still be accepted at usage points? |
| Observed behavior | Which operations actually appeared in tracking data? |

### 4.3. Effective permissions are not always a simple union

In a simple RBAC model, you can expand role hierarchy and union permissions to describe granted capabilities. A real platform also has conditions, resource policies, explicit denies, boundaries, or custom delegation rules.

Thus, distinguish:

```text
Permissions appearing in configuration
        ↓
Authorized capabilities under platform semantics
        ↓
Specific requests permitted by enforcement points in a context
```

Counting permissions is useful for inventory, yet insufficient to prove who can access which data. If a tool only builds an approximate permission set, the report must state that limitation clearly.

### 4.4. Preserve grant-source provenance

Suppose Lan receives the same role via two sources:

```text
Direct assignment:          BILLING_SUPPORT
Group customer-support-old: BILLING_SUPPORT
```

Removing one source may not remove the permission. Reviewers need to see both effective capabilities and the paths producing them.

For nested groups, a distant membership link can still affect roles in target applications. Reviews must follow the exact mapping used by the target system, rather than assuming every platform expands groups identically.

## 5. Who should own decisions?

A reviewer needs to understand both business need and permission impact. A direct manager may know what Lan is working on without understanding `iam:grant-role`. A system owner may understand the permission without knowing Lan changed teams.

Responsibilities can be divided by decision type:

| Review role | Illustrative responsibility |
| --- | --- |
| Role owner | Confirms which function the role serves and which permissions fit |
| Resource or service owner | Assesses access consequences and resource protection requirements |
| Manager or task assigner | Confirms whether the user still needs the assignment |
| Workload owner | Explains the needs of service accounts, jobs, or pipelines |
| IAM/operations team | Generates data, executes approved changes, and verifies technically |
| Security or internal control team | Reviews risks, conflicts, and evidence within assigned scope |

One person may hold multiple responsibilities if organizational structure permits. For sensitive decisions, consider independence and avoid self-certifying one's own special permissions.

### 5.1. Give reviewers enough context to decide

A list containing only person names and role names encourages bulk "keep" clicks. Reviewers need to know:

- Which business operations the role permits.
- Affected resource and data scope.
- Where the permission comes from and whether other sources exist.
- Original task or granting justification.
- Usage evidence along with limitations of that evidence.
- What changes if access is removed.
- Which items require another owner or more information.

There is no need to dump raw policies onto someone only evaluating HR need. Present business language while allowing drill-down to technical details when needed.

### 5.2. Non-response must have explicit handling

No response does not equal confirmed need. The system must define reminders, escalation, overdue marking, or organization-approved default actions.

Default handling can vary by risk and operational need. Do not invent blanket rules like "silence keeps" or "silence deletes" without knowing the impact on the reviewed target.

An item lacking evidence or a suitable reviewer should be recorded with its accurate status rather than counted as validly certified.

## 6. When should reviews happen?

### 6.1. Combine periodic cycles and events

Periodic reviews catch leftover stale permissions. Event-driven reviews address changes that should not wait until the next cycle.

Events typically warranting review include:

```text
User changes roles or leaves the organization
External personnel finish their contract
Project or workload is decommissioned
Role gains a sensitive permission
Hierarchy or group mapping changes
Resources expand to hold more sensitive data
Incident or privilege-escalation path detected
Owner of a role or service changes
```

No single cadence fits every role. Production admin rights, public document reading, and quarter-end batch job rights have different characteristics.

If using milestones like monthly or quarterly, state them as organizational policy choices backed by risk and operational rationale. This lesson does not prescribe a universal mandatory schedule.

### 6.2. Periodic review does not replace event-driven revocation

Someone leaving the organization must not keep permissions until the quarterly review begins. Identity lifecycle processes must execute needed changes when the event happens.

Role review acts as verification and drift detection for provisioning/revocation workflows. It is not an excuse to delay handling known events.

AWS IAM guidance recommends regularly reviewing and removing unused identities, roles, permissions, policies, and credentials. Applying it requires matching AWS semantics and tooling when using that platform. [AWS — Security best practices in IAM](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html).

## 7. Gathering evidence sufficient to explain decisions

### 7.1. Capture a locatable state snapshot

A review needs to know which version of roles and assignments it evaluated:

```yaml
reviewId: REVIEW-BILLING-731
scope:
  systemId: billing-platform
  tenantId: acme
roleId: role-billing-support
catalogVersion: 12
assignmentVersion: 41
capturedAt: 2026-11-26T03:00:00Z
observationWindow:
  from: 2026-08-26T00:00:00Z
  to: 2026-11-26T00:00:00Z
```

This is an illustrative data model; timestamps and observation windows are chosen for the scenario, not universal requirements.

Versions or hashes detect data drift. They do not replace capturing the content needed to explain what the reviewer actually saw. Storing only a hash without a way to retrieve the corresponding state may leave later investigations short of data.

### 7.2. Evidence categories

| Data category | What to examine |
| --- | --- |
| Role purpose | Function, owner, approver, duty description |
| Permission definition | Actions, resources, conditions, inherited roles, admin rights |
| Assignment | Subject, scope, grant source, duration, and status |
| Subject lifecycle | Position, project, contract, workload owner |
| Usage data | Activity by role or identity, observation window, coverage |
| Constraints | Relevant SSD/DSD, business limits, activation conditions |
| Operational dependencies | Rarely run jobs, recovery procedures, handover plans |
| Recent changes | Added permissions, hierarchy edits, resource expansion |

Pay close attention to permissions that control other roles. A role might not read sensitive data directly yet be allowed to edit policies, change groups, issue credentials, or deploy code under an identity with read access.

### 7.3. "Not observed in use" is a signal, not a conclusion

A quarter-end job may generate zero activity in a 30-day window. An incident recovery account may be rarely used yet serve an approved purpose. Logging may also be disabled for a service or fail to cover the right operation types.

Conversely, a permission having been used does not mean it is still needed. Activity could belong to a finished campaign or be a sign of misuse warranting investigation.

Separate the questions:

```text
Is the permission held?
Was activity observed?
Did that activity succeed or was it only an attempt?
Did that activity serve a still-valid duty?
Does the evidence fully cover the time range and access types?
```

AWS IAM Access Analyzer uses recent access information to generate findings on unused permissions within supported scopes. Tool findings support review; business decisions still require owners and context. [AWS — How IAM Access Analyzer findings work](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-concepts.html).

### 7.4. Do not infer everyone's need from the group's activity

A role having a hundred members where one person uses export permission does not mean all hundred need export. Nor can you conclude a member does not use a role if logs fail to distinguish grant sources across multiple roles with overlapping permissions.

When data granularity is insufficient, note the limitation and gather further evidence. Never turn a guess into a metric certifying need.

## 8. From evidence to concrete decisions

A useful decision must state target, action, reason, and accountable owner. "Reviewed support role" does not say what needs changing.

### 8.1. Decisions on role definitions

| Decision | When appropriate | Scope to watch |
| --- | --- | --- |
| Retain definition | Permissions, scope, and conditions still match function | Confirm exact evaluated version |
| Narrow role | Actions or resource scopes are no longer needed | Can affect all assignments using the role |
| Split role | One role bundles duties with different audiences | Requires mapping and assignment migration plan |
| Merge roles | Roles have equivalent purpose and semantics | Must check conditions, scope, hierarchy, and constraints |
| Deprecate and phase out | Role is obsolete yet dependencies need migration | Must track progress on members and resources |
| Needs more evidence | Need or impact is unknown | Cannot yet be counted as certified valid |

Two roles with the same action list are not necessarily equivalent. They may differ in resources, activation conditions, owner, or hierarchy position. Merging based solely on name or permission count can widen access.

### 8.2. Decisions on assignments

Common decisions include retain assignment, remove assignment, move to a narrower role, set expiration, or request more info.

Each decision must attach to the right grant source. If an assignment comes from a group, decide whether to alter membership, change the group-role mapping, or adjust another part of the design. Those three operations affect different populations.

For example:

```text
Finding:
  Minh transferred from support to HR.

Decision:
  Remove the BILLING_SUPPORT grant source via group customer-support-old
  for user-minh in tenant acme.

Reason:
  Support duties have ended.

Do not infer:
  Deleting BILLING_SUPPORT from the entire system.
```

### 8.3. Review outcome and execution outcome are two states

A "remove" decision may be approved yet unexecuted due to sync failure. A write succeeding at the IdP may not have reached the target application yet.

State flow can be managed as follows:

```mermaid
flowchart TD
    A["Capture data and define scope"] --> B["Reviewer evaluates"]
    B --> C{"Sufficient evidence?"}
    C -- "Not yet" --> D["Add info or reassign owner"]
    D --> B
    C -- "Yes" --> E["Save decision and reason"]
    E --> F["Verify data has not changed since decision"]
    F --> G{"Still matches?"}
    G -- "No" --> H["Re-evaluate new state"]
    H --> B
    G -- "Yes" --> I["Execute approved change"]
    I --> J["Read back and verify effective permissions"]
    J --> K["Close items meeting conditions"]
```

Do not collapse all states into a single `reviewed = true` flag. At minimum distinguish decided, executing, execution failed, and outcome verified.

## 9. Do not apply stale decisions to changed data

Suppose a reviewer certifies a role at version 12 containing only read rights. Before the system closes the review, an administrator adds refund rights at version 13.

If the system records "role certified" without checking versions, review evidence has been applied to a different definition than the reviewer saw.

Similarly, a reviewer might approve removing an old assignment, while that assignment was already replaced by another grant source for a new duty. Searching and deleting by person name and role name at runtime could hit the wrong object.

### 9.1. Java example: guarding decisions against the same state

The following example uses Java 17 or later. It illustrates a pre-application guard for decisions on **a single assignment**, not a full review system.

Assumptions:

- Target and decision are server-created, stored, and loaded from controlled sources.
- The decision-maker has already been verified for review rights in the right scope.
- `assignmentVersion` increments when the assignment under review changes.
- `rolePolicyVersion` represents the role configuration version used during evaluation.
- Current data is read under the same consistency mechanism the write step obeys.
- Decision validity limit is a policy parameter, not a universal constant for every organization.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

enum ReviewOutcome {
    RETAIN,
    REVOKE,
    NEEDS_EVIDENCE
}

record ReviewTarget(
        String assignmentId,
        String subjectId,
        String roleId,
        String scopeId,
        String sourceId
) {
    ReviewTarget {
        Objects.requireNonNull(assignmentId);
        Objects.requireNonNull(subjectId);
        Objects.requireNonNull(roleId);
        Objects.requireNonNull(scopeId);
        Objects.requireNonNull(sourceId);
    }
}

record ReviewSnapshot(
        ReviewTarget target,
        long assignmentVersion,
        long rolePolicyVersion,
        Instant capturedAt
) {
    ReviewSnapshot {
        Objects.requireNonNull(target);
        Objects.requireNonNull(capturedAt);
    }
}

record ReviewDecision(
        String reviewId,
        String reviewerId,
        ReviewSnapshot snapshot,
        ReviewOutcome outcome,
        String reason,
        Instant decidedAt
) {
    ReviewDecision {
        Objects.requireNonNull(reviewId);
        Objects.requireNonNull(reviewerId);
        Objects.requireNonNull(snapshot);
        Objects.requireNonNull(outcome);
        Objects.requireNonNull(reason);
        Objects.requireNonNull(decidedAt);

        if (reason.isBlank()) {
            throw new IllegalArgumentException("Decision reason is required");
        }

        if (decidedAt.isBefore(snapshot.capturedAt())) {
            throw new IllegalArgumentException("Invalid decision timestamp");
        }
    }
}

final class ReviewDecisionGuard {
    void requireApplicable(
            ReviewDecision decision,
            ReviewSnapshot current,
            Instant now,
            Duration maximumSnapshotAge
    ) {
        Objects.requireNonNull(decision);
        Objects.requireNonNull(current);
        Objects.requireNonNull(now);
        Objects.requireNonNull(maximumSnapshotAge);

        if (maximumSnapshotAge.isNegative()
                || maximumSnapshotAge.isZero()) {
            throw new IllegalArgumentException("Invalid snapshot age limit");
        }

        if (decision.outcome() == ReviewOutcome.NEEDS_EVIDENCE) {
            throw new IllegalStateException("Review is not ready to apply");
        }

        ReviewSnapshot reviewed = decision.snapshot();

        if (!reviewed.target().equals(current.target())) {
            throw new IllegalStateException("Review target has changed");
        }

        if (reviewed.assignmentVersion() != current.assignmentVersion()
                || reviewed.rolePolicyVersion()
                    != current.rolePolicyVersion()) {
            throw new IllegalStateException("Review snapshot is stale");
        }

        if (now.isBefore(decision.decidedAt())
                || !now.isBefore(
                    reviewed.capturedAt().plus(maximumSnapshotAge))) {
            throw new IllegalStateException("Review timing is invalid");
        }
    }
}
```

This guard rejects decisions lacking evidence, mismatched targets, changed versions, or snapshots exceeding the policy age limit. It does not decide whether the user still needs access; that belongs to evaluation.

The expiration deadline in the example is measured from snapshot capture. Exactly at expiration, the decision can no longer be applied. If a system chooses another calculation, such as from decision time, state it explicitly and implement consistently.

### 9.2. Version checks must bind to the write step

If checking happens and then another process modifies the assignment before deletion, drift can still happen. The write step needs a transaction, compare-and-set, or equivalent mechanism ensuring the exact checked version is acted upon.

An illustrative flow:

```text
Load saved decision
  → read and protect assignment to modify
  → verify target and versions
  → apply exact decision on designated grant source
  → record execution outcome
  → commit under consistency mechanism
  → verify across related points
```

Across multiple systems lacking a shared transaction, use a workflow tracking each outcome, detecting failures, and resuming safely. Do not mark total success merely because one source system accepted the request.

### 9.3. A single row version does not cover all dependencies

An assignment coming from a group also depends on membership and mapping. An inherited role also depends on hierarchy catalog and permissions of junior roles.

If those changes do not update `rolePolicyVersion` or evidence version, the simple guard above will not catch stale data fully.

Real designs must identify dependency sets and how changes to them are detected. Aggregate snapshots, configuration versions, provenance-backed hash sets, or consistent reads can be used. Do not treat the two version numbers in the example as an automatic solution for every permission graph.

## 10. Executing changes while preserving right scope

### 10.1. Modifying a shared role must consider the full impact set

Removing a permission from a role can affect every user, group, workload, or senior role using it.

Before changing, identify:

```text
Role being modified
  → which roles inherit it
  → which assignments reach those roles
  → which resources and tasks depend on them
  → which behaviors must remain allowed and which must be blocked
```

A change for one tenant must not accidentally alter a global role used by other tenants. If the catalog uses shared roles, know where conditions and scopes live before applying.

### 10.2. Splitting a role requires intentional assignment migration

An overly broad role can be split into:

```text
BILLING_SUPPORT_CORE
BILLING_REPORT_EXPORTER
BILLING_REFUND_OPERATOR
```

Creating three new roles reduces no one's permissions by itself. If everyone keeps the old role or receives all three new roles, permission scope may remain unchanged.

Assign target roles per verified duty, remove the old role source, and verify no remaining inheritance or delegation path keeps excess capabilities alive.

During transition, control the overlap window where users hold both old and new roles. Ordering must follow operational needs and constraints such as separation of duties.

### 10.3. Verify both management source and enforcement points

Complete scope-appropriate verification evidence may include:

- Role or assignment at the source reflects the target state.
- Mappings/groups do not re-grant removed permissions.
- Target applications received the change.
- Stale tokens, sessions, or caches are handled per revocation requirements.
- Out-of-scope requests are denied at enforcement points.
- Still-valid business tasks continue working.
- Remaining errors or exceptions are recorded with accurate status.

Not every review needs live probing of every production API. Verification methods should fit risk and platform; sufficient evidence is needed for whatever is declared complete.

### 10.4. Rolling back changes also needs bounds

A permission change can uncover undocumented dependencies. Have a scoped rollback path with an owner and a deadline to address the root cause.

If a permission must be restored to keep business running, document why the original decision needed adjustment and which exact permission was missing. Handing back the entire broad admin role without tracking erases the narrowing effort.

## 11. Applied scenario: reviewing BILLING_SUPPORT

### 11.1. Collected state

Suppose BILLING_SUPPORT has direct read-summary invoice permissions and inherits an old role:

```text
BILLING_SUPPORT
  ├── invoice:read-summary
  └── LEGACY_BILLING_ADMIN
       ├── invoice:export-all
       ├── invoice:refund
       └── iam:assign-role
```

The role currently has 24 subjects:

```text
19 support agents performing matching duties
 2 employees who transferred departments
 2 contractor accounts whose engagement ended
 1 service account generating quarter-end reports
```

This is hypothetical lesson data. Do not treat these counts as standard thresholds or ratios.

### 11.2. Reading evidence per question

For the role definition, the owner confirms support duties only require viewing invoice ID, status, and total amount within assigned tickets. Export, refund, and role assignment are outside that function.

For assignments, managers confirm the two transferred staff no longer handle tickets. The two contractor accounts also have no remaining basis to keep access.

For the service account, the application owner confirms the quarter-end job needs to export a reporting dataset. It does not need refunds or IAM administration.

Logs for one employee show a refund operation during an earlier incident. That proves the activity occurred in observed data, not that all support staff should keep refund permissions forever.

### 11.3. Distinct decisions for each target

| Target | Illustrative decision | Reason |
| --- | --- | --- |
| Support role definition | Use a narrow role for summary reads and drop admin inheritance | Matches current support duty |
| 19 support agents | Migrate to narrow support rights in right scope | Ongoing business need |
| 2 transferred staff | Remove support assignment from exact grant source | Old duty ended |
| 2 contractor accounts | Revoke access and process account lifecycle per policy | Engagement ended |
| Reporting service account | Use dedicated reporting role for needed input/output resources | Export need differs from support duty |
| Old role | Block new grants and retire after migrating verified dependencies | Avoid keeping broad permission bundles |

If emergency refund rights are still needed for certain staff, that must go through a separate approved design. Never keep that permission for the whole team just because it was used once.

### 11.4. Conditions to close the work

Verify agents with ongoing support duties can read the right data, yet cannot invoke export, refund, or permission admin via the support role.

The reporting service account must run on schedule within its confirmed scope. Because the job runs quarterly, verification must account for the cycle or a suitable test environment; "no errors for a few days" is insufficient evidence.

Removed subjects must hold no remaining access via direct grants, groups, or other inherited roles within the reviewed scope. Tokens/caches must be handled per revocation design.

Only when every work item has matching verification can completion be declared within scope. If one target app has not yet received the change, record that piece as still open.

## 12. Workload roles need a different reading than user roles

Role reviews often focus on employees while forgetting service accounts, pipelines, scheduled jobs, or workload identities.

For workloads, determine:

| Question | Example evidence |
| --- | --- |
| Who is accountable? | Current service owner and ops team |
| Does the workload still exist? | Deployment, scheduler, repository, and operational status |
| What must it do? | Called APIs, input/output data, run schedule |
| Where does it run? | Environment, namespace, project, or account |
| Which credentials can it obtain? | Trust relationships and credential issuance conditions |
| Who can steer it? | Rights to edit pipelines, images, commands, or runtime identity |
| Are there rare-run dependencies? | Period-end jobs, recovery, reconciliation, handover |

A workload with small read permissions that is permitted to assume an admin role must still be evaluated along the broader permission path. A pipeline holding no standing credentials can still obtain strong credentials if trust policy allows it.

Deleting a workload's role simply because it has no interactive logins is reading the wrong kind of evidence. Keeping a role merely because the workload is still deployed also does not prove every permission is needed.

## 13. Measuring role review outcomes

The number of people who clicked decision buttons does not fully reflect control effectiveness. Distinguish review coverage from remediation outcomes.

Useful metrics include:

| Metric | Interpretation |
| --- | --- |
| Owner coverage | Share of roles in scope with a valid owner |
| Decision coverage | Share of items with evidence-backed decisions out of total items to review |
| Execution coverage | Share of change decisions that were executed |
| Verification coverage | Share of changes with evidence reaching target state |
| Overdue items | Items lacking reviewer, lacking evidence, or unhandled past deadline |
| Re-granted access | Cases where removed permissions reappeared from an old source |
| Business impact | Legitimate duties disrupted by wrong decisions or incomplete rollout |
| Post-review drift | Roles/assignments changed without undergoing required evaluation |

The denominator must be explicit. A report using only processed items as the denominator hides skipped items. Items marked as needing more evidence should not be counted as certified retain decisions.

A high revocation rate is not always good. Over-revocation disrupts legitimate duties; keeping everything can reflect ungrounded approvals. Read numbers alongside decision quality and post-execution state.

## 14. Mistakes that turn review into a formality

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Looking only at role names | Misses actual permissions and scope | Show business capabilities, inherited roles, and conditions |
| Certifying only members | Role still holds excess rights for everyone | Review role definitions too |
| Looking only at direct permissions | Misses permissions via hierarchy | Expand accurately per platform model |
| Removing permission from one source | Permission remains via group or another assignment | Track provenance and effective permissions |
| Auto-removing all recently unused rights | Breaks rare-run jobs or recovery tasks | Combine usage data with owners and business cycles |
| Keeping everything seen used | Perpetuates ended needs | Confirm current purpose |
| Certifying stale snapshot after role changed | Reviewer never evaluated new permissions | Detect drift and route changed items back to review |
| Creating narrow role while keeping broad role | User capabilities do not shrink | Migrate assignments and close old grant paths |
| Marking "done" once decision is saved | Unknown whether change took effect | Track execution and verify separately |
| Missing owner defaults to keeping | Unowned roles persist indefinitely | Escalate and apply explicit overdue policies |
| Reviewing only human user accounts | Misses strong workload capabilities | Cover machine identities and who can steer them |

## 15. Key takeaways

Role reviews must answer three questions: does the role still contain the right capabilities, does the subject still need the assignment, and do provisioning mechanisms continue producing right outcomes?

Reliable decisions rely on clearly located data accounting for inherited roles, resource scopes, grant sources, and limits of usage evidence. Decision-makers need sufficient context to explain why access is retained, removed, modified, or held for more information.

Review outcomes translate into permission changes only when executed on the exact reviewed target and state. Verifying at both source and enforcement points distinguishes a saved decision from an adjusted access boundary.

## References

- [NIST CSRC — Role Based Access Control FAQ](https://csrc.nist.gov/projects/role-based-access-control/faqs): foundations on user, role, permission, hierarchy, and constraint relationships.
- [Microsoft Learn — What are access reviews?](https://learn.microsoft.com/en-us/entra/id-governance/access-reviews-overview): governance example for reviewing memberships, app access, and role assignments.
- [AWS IAM — Security best practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html): guidance on reviewing identities, roles, permissions, policies, and credentials.
- [AWS IAM — Understand how IAM Access Analyzer findings work](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-concepts.html): scope and data behind access analysis findings.
