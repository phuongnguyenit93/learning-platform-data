# Designing Access Review

An employee transfers departments yet retains old report-exporting permissions. A contractor finishes their contract yet remains in the support group. A service account still holds administrative privileges after a project no longer has an owner. These situations show that granting permissions properly at the start is insufficient: organizations must also verify whether those permissions remain necessary.

Access review is the deliberate process of reviewing existing access permissions, making decisions to retain, revoke, or modify them, and then tracking execution until evidence exists. In this practice lab, learners design an access review campaign for a multi-tenant SaaS service, covering human users, administrators, and workload identities. The focus is on effective permissions, decision-making accountability, and the ability to prove unneeded permissions have been remediated.

## 1. Defining the Problem and Boundaries

Assume the service has an admin portal, business APIs, a report repository, and background tasks. Permissions can arise from directly assigned roles, group memberships, or inherited roles. Some identities are managed by external systems and synchronized into the application.

The review campaign needs to answer four questions:

1. Which subject currently holds which permissions, on which resources or tenants?
2. From which source do the permissions originate, and is there still a valid business justification?
3. Who has sufficient information and authority to decide?
4. Following the decision, have actual permissions changed as requested?

Access review does not replace per-request authorization checks. A decision to retain permission does not allow bypassing MFA, tenant scope, assignment expiration, or other access conditions. Periodic reviews also do not replace locking accounts and revoking permissions immediately upon offboarding or security incidents.

Capstone deliverables include campaign policy, data model, reviewer selection rules, decision execution flow, evidence package, and test cases. Never treat a list marked "reviewed" as a complete result without knowing whether permissions slated for revocation have disappeared at target systems.

## 2. Finalizing Review Scope and Cadence

A campaign is a review cycle with a defined scope, data snapshot timestamp, and processing deadline. Policy must specify subject types, permission sources, tenants, resources, and permission types included in the campaign.

Example policy for the practice lab:

| Permission Group | Review Scope | Illustrative Cadence | Triggers for Early Action |
|---|---|---|---|
| Tenant administration | Account and permission management roles | Monthly | Team transfer, owner change, anomalous grant detection |
| Data export | Per-tenant report export permissions | Monthly | Task completion, change in permitted data types |
| Business users | Job-based roles | Quarterly | Role transfer, offboarding, contract end |
| Workload identities | Service account or workload roles | Quarterly | Service retirement, owner change, integration scope change |
| Emergency privileges | Every activation and remaining active assignments | After each use | Overdue or activity outside recorded purpose |

The cadences above are hypothetical choices of the practice lab, not mandatory schedules for every organization. Learners must justify chosen schedules based on permission impact, staff turnover rate, and review capacity.

For each campaign, define at least:

```text
campaignId
scopeDefinition
sourceSystems
snapshotTime
reviewDeadline
remediationDeadline
policyVersion
campaignOwner
```

Do not lump every permission of every system into a single cycle if reviewers lack capacity to process it. Cycles can be split by resource or impact level, provided a way exists to detect gaps between campaigns. Out-of-scope permissions must be explicitly recorded, never vanishing from reports without explanation.

## 3. Inventorying Sources and Checking Completeness

HR sources identify employment status and reporting lines; they do not necessarily reflect full effective permissions inside applications. IAM role catalogs can also miss local accounts or permissions assigned directly at target applications.

Therefore, authoritative sources must be identified per data type:

| Data | Source Used | Checks to Perform |
|---|---|---|
| Employee, contract status | HR source or contract records | Update timestamp and linkage to technical identities |
| Accounts and tenants | Directory and target applications | Local accounts, unlinked accounts, disabled accounts |
| Direct assignments | IAM and target applications | Stable ID, role, scope, expiration, revocation state |
| Group memberships | Directory or identity provider | Nested groups, members from other sync sources |
| Role–permission | Policy store or application | Role definition version at snapshot time |
| Workloads and owners | Service catalog or workload identity store | Service still running, owner still active |
| Access activity | Logs of relevant systems | Coverage, retention, sources missing data |

Each data pull must record timestamp, pagination completeness, source errors, and reconcilable counts. A snapshot checksum only helps detect changes in collected data; it does not prove collection was complete.

If a critical source is unreachable or returns incomplete data, mark the corresponding portion as insufficient data and block declaring the campaign complete in that scope. Never represent a sync failure as "no permissions requiring review."

## 4. Reviewing Effective Permissions and Grant Paths

The initial technical unit may be an assignment, whereas business decisions usually care about effective permission on a resource. These two units do not always align.

Example:

```text
Linh
  ├─ direct assignment → REPORT_EXPORTER → report.export in tenant A
  └─ group member Ops-A → role DATA_OPERATOR → report.export in tenant A
```

If a reviewer concludes Linh no longer needs to export reports in tenant A, deleting the direct assignment fails to achieve the goal because the path through the group remains. Conversely, deleting the entire `Ops-A` group could strip permissions from many other people or affect out-of-scope tenants.

Each review item should link:

- Stable subject and identity type: employee, contractor, or workload.
- Active permission or permission set.
- Resource and tenant scope.
- All relevant grant paths in collected data.
- Assignments, memberships, and role definition versions creating those paths.
- Purpose, expiration, approval source, and relevant owners.

Permissions serving the same responsibility can be grouped into one item for reviewer clarity, while preserving traceability to each individual grant path. When permissions arrive through shared groups, route changes to the proper owner and assess impact before execution. Never arbitrarily edit a global role solely to revoke one person's access.

For nested groups, the permission calculator must handle cycles and technical depth limits explicitly. If the graph cannot be fully computed, mark the result undetermined; never infer that finding no path means having no permission.

## 5. Creating Snapshots and Managing Concurrent Changes

Snapshots tell reviewers which state they are evaluating. They must store stable IDs, timestamps, and versions of assignments, memberships, roles, and necessary owner relationships. Never overwrite old snapshots when sources change.

However, the system keeps operating during the review. An assignment may be revoked, re-granted, or have its scope changed after the snapshot timestamp. Policy must separate three datasets:

1. Baseline: state at snapshot time, forming the basis for initial decisions.
2. Delta: changes occurring after that timestamp, tracked separately.
3. Current state: data checked prior to execution and during verification.

For example, a reviewer approves revoking assignment `ra-71` version 3. Before the job runs, the assignment is modified to version 4 with a different scope. The job must not silently apply the old decision onto the new content. It must detect the conflict, load current state, and return the item to an appropriate review flow.

Newly arising permissions can enter a supplemental cycle or the next campaign per policy. For sensitive permissions, an early handling path is needed. Reports must state clearly which baseline was reviewed and which deltas remain open; never use an old snapshot to claim all current permissions are certified.

## 6. Assigning Reviewers with Sufficient Authority

Direct managers typically understand job needs, yet may not grasp a permission's impact on a system. Resource owners understand data and business logic, yet may not know staff transferred roles. Thus sensitive permissions often require combining both perspectives.

Assignment design for the practice lab:

| Case | Primary Reviewer | Additional Check |
|---|---|---|
| Routine business permissions | User's manager | Resource owner when permission description is unclear |
| Administrative or export permissions | Resource owner | Need confirmation from manager and independent approver per policy |
| Workload permissions | Service owner | Target resource owner confirms required scope |
| Reviewer's own permissions | Another authorized person | Block self-certification |
| No valid owner | Campaign owner takes intake | Escalate to designate owner or manage risk |

Users self-declaring need adds useful context, yet does not replace independent decisions when policy requires them. Campaign creators also do not automatically hold permission to approve every permission in the campaign.

If a reviewer goes on leave or departs the organization, permit delegation recording delegator, delegate, rationale, and timestamp. The system must verify the delegate holds authority and creates no conflict of interest. Never let users pick an arbitrary colleague to approve their own permissions.

Reviewers may only view items within their assigned responsibility and appropriate scope. Business justifications, HR data, and account info can be sensitive; the UI only needs to display enough to decide, without attaching secrets or tokens.

## 7. Defining Decisions and Evidence

A generic "Approve" button easily confuses confirming ongoing need with granting new permissions. In this campaign, use unambiguous decisions:

| Decision | Meaning | Next Condition |
|---|---|---|
| `RETAIN` | Existing permission remains needed in reviewed scope | Store rationale, certification horizon, and decider |
| `REVOKE` | Permission or grant path must be revoked | Create remediation request and verify at target system |
| `MODIFY` | Needs narrowing or changing permission | Describe target state; handle any new grant via proper approval |
| `ESCALATE` | Cannot conclude due to missing data or authority | Assign owner and SLA; not yet counted as complete |

A `RETAIN` decision does not extend an assignment's `expiresAt`. If an assignment is nearing expiration and the business needs it continued, renewal must go through the authorized granting workflow. Similarly, `MODIFY` is not license to arbitrarily grant stronger roles.

Information reviewers should weigh includes current job, data type, tenant scope, resource owner, expiration, most recent approval, and usage activity with known coverage. "Unused for 60 days" is a signal to inspect, not automatic proof of excess permission: incident recovery permissions may be rarely used yet still vital.

Conversely, recent activity does not prove legitimate need. That activity might stem from automated tasks, a misused account, or the very permission needing revocation. Reviewers must state business-need rationales rather than merely rubber-stamping a last-used metric.

Decisions must bind to the exact reviewed content: subject, role or permission, scope, grant paths, and snapshot version. If decision-affecting components change significantly, require re-evaluation rather than keeping the old sign-off.

## 8. Minimal Data Model

Separate campaign, review item, decision, and remediation data so "decided" is never confused with "remediated." A conceptual structure may include:

```text
Campaign
  id, scope, snapshotId, policyVersion
  ownerId, reviewDeadline, remediationDeadline, status

ReviewItem
  id, campaignId, subjectId, subjectType, tenantId
  entitlement, resourceId, grantPaths, sourceVersions
  reviewerAssignments, reviewState

Decision
  id, reviewItemId, decisionVersion, decisionType
  targetState, rationale, reviewerId, decidedAt
  reviewedSnapshotId, reviewedContentDigest

Remediation
  id, decisionId, targetSystem, targetObjects
  expectedVersions, desiredState, executionState
  attempts, lastError, verificationEvidenceId
```

Example of a data-export revocation item:

```yaml
reviewItemId: review-104
campaignId: tenant-a-review-01
subjectId: person-82
subjectType: HUMAN
tenantId: tenant-a
entitlement: report.export
grantPaths:
  - pathId: path-direct-71
    sourceObjectId: ra-71
    sourceVersion: 3
  - pathId: path-group-19
    sourceObjectId: membership-19
    sourceVersion: 8
reviewState: DECIDED
decision:
  type: REVOKE
  targetState: NO_EFFECTIVE_REPORT_EXPORT_IN_TENANT_A
  rationale: User moved to a job that no longer requires exporting reports.
  reviewerId: resource-owner-4
  version: 1
remediation:
  executionState: PENDING
```

This is illustrative design data, not a revocation command. The execution component must still determine concrete operations on each source and assess group-path impact. The `targetState` string describes the desired end state; it does not replace defining the effective-permission evaluation algorithm.

Retain decision version history. Never overwrite rationale or decider post-execution to make records match new state. If a decision needs changing, create a linked version with rationale and corresponding authority checks.

## 9. Separating Review State and Execution State

Review state can use `PENDING`, `IN_REVIEW`, `DECIDED`, and `ESCALATED`. Execution state can use `NOT_REQUIRED`, `PENDING`, `APPLYING`, `VERIFY_PENDING`, `VERIFIED`, `CONFLICT`, and `FAILED`.

Example of an item decided for revocation whose target API failed:

```text
reviewState    = DECIDED
decision       = REVOKE
executionState = FAILED
```

That item has been processed by the reviewer, yet the permission is not proven revoked. Do not display it as a complete success.

Overall flow:

```mermaid
flowchart TD
    A[Collect and reconcile data] --> B[Create snapshot and review items]
    B --> C[Assign authorized reviewers]
    C --> D{Decision}
    D -->|Retain| E[Store rationale and confirmation horizon]
    D -->|Revoke or modify| F[Check current state]
    D -->|Insufficient basis| G[Escalate with owner and deadline]
    F --> H[Execute controlled change]
    H --> I[Read back and verify effective permissions]
    I --> J{Reached target state?}
    J -->|Yes| K[Record verification evidence]
    J -->|No| G
```

Retain decisions typically require no target-system changes, yet still must detect drift relative to reviewed content. If a sensitive permission was simultaneously added to the role, an old retain mark does not certify that expansion.

## 10. Safe and Repeatable Revocation Execution

The execution component receives authority-checked decisions, never an arbitrary list of IDs from a client. It must verify campaign, decision version, tenant, and current object state before modifying anything.

Suggested sequence:

1. Verify decision remains valid and un-superseded.
2. Load target assignment or membership from the source managing that exact object.
3. Compare ID, scope, and version against expected conditions.
4. Assess impact if the change affects multiple people or multiple permissions.
5. Perform the minimal operation required to reach target state.
6. Persist request outcome and transition to awaiting verification.
7. Read back from the target system, recompute effective permissions, and check remaining grant paths.

Each operation needs an idempotency key or equivalent mechanism, bound to decision, version, and target object. Retries after network errors must not create a new assignment or affect another tenant. If an assignment is already deleted, still verify target state rather than reporting success merely because the API returned "not found."

With synchronized systems, deleting permissions at the target application may be re-granted by a directory source. The job must modify the source controlling the exact grant path or coordinate with that source's owner; then verify after synchronization converges. A temporary change on a replica is not durable revocation.

If a source lacks automated mutation support, a task can be created for an operator, yet the task is closed only after readback evidence exists. Do not treat a screenshot of clicking submit as sufficient evidence for every permission type.

Revoking an assignment may not block already issued sessions or tokens. For sensitive permissions, the remediation plan must specify whether to revoke sessions, invalidate authorization caches, block generated file downloads, or handle dedicated credentials. Deleting an assignment does not by itself prove all associated bearer tokens or access keys are invalidated.

## 11. Designing Deadlines and Exceptions

No response before the deadline does not equal consent to retain permissions. Policy must specify overdue actions: reminders, escalation to authorized actors, temporary restriction, or auto-revocation for pre-defined permission classes.

Never apply a single identical default to every permission. Auto-revoking overdue temporary data-export permissions may align with published policy; abruptly revoking permissions of a workload processing critical business operations can cause outages. For workloads, create a plan to narrow scope or transfer identity and accountable owner while still addressing unowned-permission risk.

Exceptions must be governed records containing:

- Permission, subject, and scope temporarily permitted to remain.
- Specific risk, rationale, and compensating controls.
- Accountable owner and authorized approver.
- Expiration timestamp and re-evaluation conditions.
- Link to review item and follow-up remediation plan.

Never use "legacy system" as an indefinite exception. Exceptions must not silently renew with each new campaign. Upon exception expiration, the system must route it back into a predefined remediation flow.

In this capstone policy, exception items are still reported separately. A campaign closes only when every item has a valid resolution: retained permissions have justified decisions; changes are verified; or valid policy-accepted exceptions exist. No item may remain missing data, awaiting reviewer, conflicted, or failed execution without an approved handling plan.

## 12. Handling Workload Identities and Special Privileges

Service accounts lack HR managers in the usual sense. Reviewers need to know which service it serves, who is accountable, which target resources it needs to access, and how credentials work.

Do not treat "last login was long ago" as sufficient reason to delete a workload. A quarterly job or standby service runs infrequently. Cross-check job schedules, deployment configs, logs with known coverage, and service owner confirmation.

If no owner can be found, that is an item requiring dedicated handling. A valid owner can be designated, permissions narrowed, workload migrated to a managed identity, or the workload decommissioned per plan. Assigning an arbitrary owner just to fill a field does not solve operational accountability.

For emergency admin roles, review both lingering assignments and individual activations: who used them, for how long, for what reason, and whether privileges ended. Having been activated during an incident does not mean needing a permanent standing assignment.

For multi-tenant users, decisions retaining permissions in tenant A must not apply to tenant B. External identities or linked accounts must reconcile via stable IDs with source context; matching emails are insufficient to assert two accounts belong to the same subject.

## 13. Evidence Package and Monitoring Metrics

The evidence package should allow an authorized person to reconstruct the process without relying on verbal assurances. It includes scope definitions, snapshots and data sources, reviewer assignments, decision versions, change requests, and verification results.

Log timestamps, actors, targets, tenants, versions, and correlation IDs for critical state transitions. Restrict evidence modification rights, manage history, and set retention per organizational policy. Exclude secrets or unnecessary full personal data from review records.

Metrics must clearly separate denominators:

| Metric | How to Interpret |
|---|---|
| Data coverage | Sources and objects in scope reconciled versus required collection scope |
| Decision rate | Items with valid decisions divided by eligible items in baseline |
| Verified remediation rate | Items needing change that reached target state divided by total items needing change |
| Overdue count | Separate reviewer overdue, remediation overdue, and expired exceptions |
| Revocation latency | Time from effective decision to verified permission block |
| Unresolved delta | Post-snapshot changes not yet evaluated per policy |

For example, a baseline has 100 items: 60 retain, 25 revoke, 10 modify, and 5 insufficient basis. You can report 95 items have final decisions while 5 remain escalated; do not report the whole campaign complete. If only 20 of 35 items needing change are verified, remediation rate is `20/35`, not `20/100` and not 100% because reviewers clicked buttons.

If item count grows due to discovering omitted permissions, version the scope and denominator or report a supplemental cycle. Never silently change denominators to make completion percentages look prettier. High or low retention rates alone do not prove review quality; inspect data completeness, rationales, and remediation outcomes.

## 14. End-to-End Practice Scenario

Create synthetic data for tenant A including user Binh, reviewer Ha, and workload `invoice-sync`. Binh previously worked in support and just transferred to another department. Binh holds report-exporting permission via both a direct assignment and the `Ops-A` group; the workload holds invoice-writing permissions plus unexplained admin permissions.

Execute in order:

1. Capture baseline of accounts, assignments, groups, roles, and owners; verify complete data from target applications.
2. Create review item for Binh's report-export permission, retaining both grant paths in the record.
3. Assign report owner to decide after receiving transfer info; block Binh from self-approving.
4. Record decision that Binh no longer needs report-export permission at A.
5. Create action to revoke direct assignment and handle group path per group owner's authority, assessing other permissions Binh would lose.
6. Verify effective permissions post-change, including post-sync and on old sessions per revocation policy.
7. For `invoice-sync`, require service owner to justify minimal permissions; narrow admin rights via a tested plan while keeping invoice write capability if still needed.
8. Before closing the campaign, put a new role change into delta and verify it is not mistakenly covered by a baseline approval mark.

Learners must explain why the chosen actions reach the exact target state without impacting other subjects. If the solution involves deleting a shared group or editing a global role, identify impacts and proper approval flows; never treat that as the default step.

## 15. Testing and Acceptance Criteria

The test suite must cover valid decisions, denied operations, source failures, and gaps between decisions and effective permissions.

| Test Case | Outcome to Achieve |
|---|---|
| Assigned reviewer retains still-needed permission | Saves exact principal, scope, rationale, and version; does not auto-extend assignment |
| User self-certifies sensitive permission | Blocked or routed to independent approver per policy |
| Reviewer alters ID to another tenant's item | Rejected at backend, not merely hidden in UI |
| Data source misses one page | Missing data detected; campaign not marked complete |
| Permission with two grant paths | Deleting one path does not mark effective permission gone |
| Assignment changes version after decision | Moves to conflict or re-evaluation; never blindly applied |
| Membership managed by external source | Modified at right source and verified not re-granted by sync |
| Reviewer fails to respond | Overdue policy executed; does not default to retaining permission |
| Revocation API times out after target changed | Safe retry, readback, and no duplicate side effects |
| API returns success yet permission persists | Keep unverified or failed status; campaign incomplete |
| Old token remains usable | Detected and handled within published revocation bound |
| Workload lacks owner | Has remediation owner, clear deadline, and risk plan; never auto-marked retain |
| New permission arises after snapshot | Tracked in delta or supplemental cycle |
| Expired exception | Returns to remediation flow; never silently renewed |
| Export campaign dossier | Contains complete required evidence and readable only by authorized actors |

Capstone passes when learners prove three links: source data covers scope; reviewers decide on exact permissions and versions; execution outcomes reach target state in real systems. Retained items must have justification, modified items must have verification evidence, and exceptions must have owners and valid expirations.

A valuable access review design keeps access permissions aligned with current responsibilities. It connects identity data, business needs, and revocation mechanisms into an auditable workflow, rather than merely adding another periodic click-to-confirm cycle.
