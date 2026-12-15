# Access Review

## 1. What problem does access review solve?

**Access review** is a deliberate review activity to determine whether existing access permissions remain necessary, appropriate, and compliant with policy. In identity governance, review outcomes must lead to decisions with accountable owners and verifiable remediation actions.

An employee may be validly granted access when joining a project, yet retain that permission after transferring departments. A workload may continue accessing data even though the application using it has been decommissioned. Successful authentication or past approval does not prove those permissions remain appropriate in the present.

Access reviews help detect accumulated permissions over time, unowned permissions, unnecessary privileged access, accounts not linked to valid identities, and permission combinations creating segregation of duties conflicts. It is a mechanism for maintaining the principle of least privilege throughout the identity lifecycle.

Related activities should be distinguished:

| Activity | Primary question | Typical timing |
|---|---|---|
| Access request approval | Should the requested permission be granted? | Before granting or expanding permissions |
| Access review | Is existing access still appropriate? | Periodically or upon events |
| Provisioning/deprovisioning | How are permission changes executed on the target system? | When granting, modifying, or revoking access |
| Runtime access check | Is the subject allowed to perform this action right now? | At the time of resource usage |
| Audit | Is there evidence showing controls were executed? | On schedule or during investigations |

The terms **access certification** or **recertification** are commonly used when accountable parties re-confirm permissions in a formal review campaign. Terminology may vary across organizations; what matters is that scope, decision authority, and outcome handling are clearly defined.

## 2. Review actual permissions, not just requested lists

Permissions on target systems can differ from data in the IAM request portal. There may be permissions granted directly by administrators, permissions inherited through groups, nested roles, or local accounts that bypassed standard workflows. Reviewing only approved requests will miss these access paths.

A review campaign must clearly specify what is being examined:

- **Identity:** employee, partner, or workload along with status and accountable owner.
- **Account:** specific account in a directory, application, or target platform.
- **Assignment:** relationship between an account or identity and a group, role, entitlement, or resource.
- **Effective access:** actual access capability after computing direct grants, inheritance, and relevant conditions.
- **Role definition:** the set of permissions contained in a role; this can be a separate review target from who is assigned that role.

An **entitlement** is a manageable unit of permission or access capability, such as report read access or membership in an admin group. A role can contain multiple entitlements. Approving role membership does not itself prove every entitlement inside the role is properly designed.

Example:

```text
Identity employee-208
  -> account reporting/u208
      -> direct assignment: report-reader
      -> group finance-analysts
          -> role report-reader
          -> permission export-sensitive-report
```

If only the direct assignment `report-reader` is removed, the user may still receive the same permission through the group. If the entire group is removed to revoke report export permissions, other still-needed permissions may be lost. Reviewers must understand grant sources and the impact of proposed actions.

Reviews must also see permission combinations. A single permission may appear reasonable, yet combined with permissions in another application it could allow the same person to both create and approve a transaction. This is a **Segregation of Duties — SoD** issue.

## 3. Define scope and data quality before opening a review

A **review campaign** is a review cycle with defined scope, owners, data snapshot cutoff, and deadlines. A campaign should not be launched with an account list leaving reviewers to guess what they must confirm.

Scope must answer:

1. Which systems, environments, resources, and permission types are covered?
2. Which identity types are examined: employees, partners, admin accounts, workloads?
3. Are we reviewing group memberships, role assignments, granular entitlements, or effective permissions?
4. Where is data collected from, and as of when is it current?
5. Who decides, who executes revocations, and who confirms completion?
6. Which entities are not yet covered or lack sufficient data for evaluation?

Data must be reconciled against appropriate authoritative sources. A directory may show group memberships, while an application still holds local assignments. HR data helps verify employee status but does not itself describe all production permissions.

If a connector loses connectivity, an empty list does not mean the system has no permissions needing review. "Collected and found zero objects" must be distinguished from "failed to collect data."

Common data quality issues include:

| Issue | Risk to review outcome | Remediation approach |
|---|---|---|
| Account cannot be linked to an identity | Unknown who is accountable and whether access is still needed | Investigate identity linkage and route to clear resolution flow |
| Entitlement has cryptic technical name | Reviewers approve by name without understanding impact | Add business description, scope, and owner |
| Missing grant source or inheritance path | Revoking at the wrong point or failing to remove access | Collect assignment sources, nested groups, and related links |
| Stale data | Decisions based on outdated state | Display freshness, resynchronize, or handle discrepancies |
| Duplicate review items | Inaccurate progress counts or conflicting decisions | Use stable identifiers and normalization rules |
| Missing owner | Cannot locate an authorized reviewer | Escalate and manage as a governance gap |

Hard-to-verify items should not be dropped from a campaign only to report full coverage. Unevaluated portions must be surfaced alongside the owner responsible for addressing them.

## 4. Select reviewers with sufficient knowledge and authority

Reviewers need to know both business need and permission meaning. Direct managers typically know what employees are doing, whereas application or data owners understand what impact an entitlement carries.

| Reviewer | Strength | Limitations to note |
|---|---|---|
| Direct manager | Knows tasks and work relationships | May not understand technical permission details |
| Application owner | Understands roles, entitlements, and operational impact | May not know each employee's current tasks |
| Data owner | Evaluates data purpose, scope, and sensitivity | May need support on permission grant paths |
| Workload owner | Confirms purpose and lifecycle of machine identities | Must prove the workload still exists and is actively managed |
| Independent control team | Evaluates conflicts, exceptions, or high-risk permissions | Cannot replace business context from the owner |

Organizations may choose single or multi-layer reviews based on risk. If two independent confirmations are required, one person holding two roles does not automatically count as two independent reviewers.

Self-review can supply context on need, but should not default to the final decision for the reviewer's own permissions. Appropriate independence rules must apply, especially for administrative rights and sensitive data.

Out-of-office delegation must specify the delegate, scope, and validity period. Systems should record both the original assignee and the actual decision-maker while checking authority at action time. Do not let requesters or subjects arbitrarily choose who will certify their own permissions.

## 5. Information to display for each review item

A **review item** is the unit on which a reviewer makes a decision, such as an entitlement assignment for an account within a specific scope. A unit that is too broad, like "all permissions of an employee," can obscure sensitive privileges; a unit that is too granular without context strips reviewers of their ability to evaluate.

Each item should provide enough information to answer "who has what permission, where, why, and is it still needed":

- Identity, associated account, identity type, and active status.
- Department, task, or workload owner needed for evaluation.
- System, environment, entitlement, and resource scope.
- Plain-language description of permission impact, especially abilities to modify, export, or administer data.
- Direct or inherited grant source, grant timestamp, and expiration date if any.
- Original request justification or grant basis, plus relevant job role changes.
- Usage signals, risk, segregation of duties conflicts, and previous review outcomes.
- Collection timestamp and any missing data gaps.

"Last used" is only one signal. Having no usage record may be due to missing logs, unsynchronized data, or unmonitored actions. Conversely, recent usage does not prove the permission is authorized or necessary.

An incident-recovery permission may be rarely used yet still have a legitimate need. Reviewers must weigh emergency access mechanisms, validity periods, and related controls rather than automatically keeping or revoking based solely on days of inactivity.

## 6. Decision types and accompanying responsibilities

An interface with only an "approve" button easily loses cases lacking sufficient info or needing scope reduction. The decision set must reflect how the organization acts after the review.

| Decision | Meaning | Next step |
|---|---|---|
| Retain | Current access remains needed and fits reviewed scope | Record decision-maker, justification, and review timestamp |
| Revoke | Permission is no longer appropriate or needed | Create revocation action and track until verified |
| Modify | Only part of the permission or duration is still needed | Define target state; process change per policy |
| Need more info | Insufficient basis to decide | Assign someone to clarify with deadline; keep open |
| Reassign reviewer | Current reviewer lacks knowledge or authority | Reassign to right person, preserving history and accountability |
| Time-bound exception | Valid need exists, but a policy deviation must be managed via exceptions | Record owner, basis, compensating controls, and re-evaluation date |

Modifying to a different role could inadvertently add new permissions. Before-and-after scopes must be compared; any expansion beyond existing permissions must go through corresponding provisioning checks or approvals. Access reviews are not a shortcut to self-grant extra privileges.

Exceptions do not mean every risk is marked resolved. Exceptions require authorized acceptance, clear scope, duration, and remediation ownership. Upon expiration, the system must re-evaluate or execute the predefined action.

A review record also does not erase the history of an out-of-process grant. Findings must be logged and root causes addressed, even if the final decision is to retain access due to a valid current need.

## 7. Campaign lifecycle: decision and fulfillment are separate parts

A campaign can pass through the following stages:

```mermaid
flowchart TD
    A[Define scope and data sources] --> B[Collect, reconcile, and lock snapshot]
    B --> C[Assign reviewers]
    C --> D[Evaluate each item]
    D --> E{Sufficient basis?}
    E -->|Not yet| F[Supplement info or escalate]
    F --> D
    E -->|Yes| G[Record decision and justification]
    G --> H{Permission change needed?}
    H -->|No| I[Store decision evidence]
    H -->|Yes| J[Execute change]
    J --> K[Reconcile actual permissions]
    K --> L{Target state reached?}
    L -->|Not yet| M[Handle error and track]
    M --> J
    L -->|Yes| N[Complete action]
    I --> O[Summarize results and remaining open items]
    N --> O
```

Decision states such as `PENDING`, `RETAIN`, `REVOKE`, `MODIFY` and separate remediation states such as `NOT_REQUIRED`, `QUEUED`, `APPLYING`, `FAILED`, `VERIFIED` may be used. These are conceptual examples; exact state names matter less than not mixing reviewer opinions with execution outcomes.

Example of an item decided for revocation but not yet finished processing:

```yaml
campaignId: review-finance-2026-q4
itemId: item-0042
snapshot:
  capturedAt: "2026-11-20T02:00:00Z"
  subjectId: employee-208
  accountId: reporting-u208
  entitlementId: export-sensitive-report
  resourceScope: finance-project-a
  assignmentId: assignment-783
  assignmentVersion: 4
  grantSource: direct
decision:
  outcome: REVOKE
  reviewerId: data-owner-017
  reason: "No longer participating in project A"
  decidedAt: "2026-11-21T09:15:00Z"
remediation:
  state: QUEUED
  operationId: revoke-item-0042
```

This example is illustrative data, not a schema for a specific product. The system must authenticate the reviewer and check authority server-side; do not trust an arbitrary `reviewerId` sent in a request.

### Expiration and non-response

Silence must not be treated as an intentional decision to retain access. Workflows need reminders, escalations, and overdue handling. Policy may specify that certain permissions expire automatically when unconfirmed, but this must be recorded as a policy-driven action, not logged as reviewer approval.

If a campaign allows closing the decision phase before revocation finishes, reports must separately show open actions with their owners and deadlines. Do not declare all access cleaned up merely because every reviewer clicked a button.

## 8. Snapshots, concurrent changes, and inherited permissions

Reviews often span multiple days while permissions and HR statuses continue changing. A **snapshot** identifies what data the reviewer saw; it does not guarantee that data remains current at execution time.

Suppose a reviewer decides to delete assignment version 4. Before the connector executes, that assignment was already deleted and a new assignment was created for a different need. Relying solely on username and entitlement could cause the old command to hit the wrong object or delete permissions granted by a new workflow.

Decisions must link to assignment identifiers, versions, or sufficiently reliable grant-source markers. Before execution, compare current state with the reviewed object. If changes affect the decision, re-evaluate or escalate; never silently assume an old decision covers subsequent changes.

Two common organizational models exist:

- **Snapshot-based review:** lock a set of items at a specific point, track subsequent changes separately, and check deltas before execution.
- **Live-data review:** update campaign info per explicit rules; significant changes must force item re-evaluation rather than mechanically keeping old decisions.

For inherited permissions, distinguish the goal of "removing one grant source" from "eliminating effective access." Removing one source is insufficient if another path remains. Conversely, to eliminate a permission, modifying a shared group may impact many other subjects and requires separate impact analysis.

If a role changes its contents during a review, a prior decision to retain the role does not automatically certify newly added entitlements. Review the role definition or affected members per permission change policy.

## 9. Executing revocations and verifying effectiveness

A `REVOKE` decision must become an action with an ID, owner, deadline, and outcome. For connected systems, connectors can execute automatically; for unintegrated apps, manual tasks may be used but still require reconciliation evidence.

An execution workflow includes:

1. Re-check the target object, grant source, and decision validity.
2. Identify required changes and related impacts.
3. Send the operation to the target system and record a stable operation ID.
4. Handle timeouts or retries against actual state, avoiding unintended duplicate actions.
5. Read back or reconcile permissions to confirm completion criteria.
6. Record remaining items, errors, and accountable owners if target state is not reached.

A "request received" response does not prove permissions were revoked. Many systems sync asynchronously or use caches; determine the appropriate verification source and timing.

Even after an assignment is deleted, active sessions, tokens, or local permissions may remain valid depending on application mechanics. For high-risk permissions, revocation plans must account for remaining access paths and technical limitations. Do not claim every token immediately loses validity just because group membership changed.

When an employee leaves or an account shows signs of compromise, do not wait for a periodic campaign to finish before acting. Route to authorized deprovisioning or incident response workflows, and link evidence back to the review item so old actions do not inadvertently re-grant or retain access.

If a remediation action partially fails across multiple systems, report completed parts and pending parts accurately. Do not restore revoked permissions merely to bring all systems to the same state if doing so re-opens inappropriate access.

## 10. Designing risk-based review cadences

Frequency should be based on permission impact, resource sensitivity, rate of change, and other controls. No single cadence fits every entitlement.

Situations that can trigger off-cycle reviews include department transfers, workload owner changes, contract expiration, project completion, detected segregation of duties conflicts, or significant changes to role contents.

| Trigger method | Strength | Aspects to control |
|---|---|---|
| Periodic | Predictable coverage schedule and easy tracking | May detect changes late between cycles |
| Event-driven | Close to when permission needs change | Depends on event quality and completeness |
| Risk-signal-driven | Focuses on high-impact cases | Risk scores and input data may be missing or wrong |
| Combined | Provides both periodic coverage and early change handling | Must avoid duplicate items and conflicting decisions |

Automated recommendations can help prioritize items, such as privileged access on unowned accounts or permissions persisting after role changes. Recommendations must show their basis. Do not treat a low risk score as proof that access is still needed.

For workloads, reviewers must verify the service is still active, which functions require which access scope, whether the owner remains valid, and whether credentials are properly managed. Lacking a human line manager is no reason to exclude workloads from governance.

## 11. Example: employee transferring out of finance

Minh used to be a finance specialist granted read report access and sensitive data export permissions for project A. After moving to operations, Minh still needs to view some summary reports but no longer has duties to export detailed data.

In the campaign:

1. HR data shows Minh changed departments; application data shows the account remains active.
2. The reviewer sees read permissions granted via a shared group and export permissions assigned directly.
3. The new manager confirms the need to view summary reports. The data owner confirms export access is no longer needed.
4. The export item receives a `REVOKE` decision; the read item is evaluated for the still-needed scope.
5. The system re-checks the direct assignment before deletion, executes, and reconciles against the application.
6. If export access still exists via another role, the action has not achieved eliminating effective access. Analyze remaining grant paths and remediate under proper authority.
7. Completion evidence is recorded only when defined verification criteria are met. Limitations regarding active sessions or tokens are documented and handled separately if needed.

A poor handling approach is keeping all permissions because Minh recently logged in. Another poor approach is deleting all finance permissions without checking current work impact. Reviews deliver value when decisions rely on specific needs and understand grant paths.

## 12. Evidence and metrics must not hide remaining work

Review records should preserve campaign scope, data sources, snapshot timestamps, items, reviewers, justifications, decisions, delegations or exceptions, and execution outcomes. Each change must link from the decision to the operation ID and reconciliation evidence.

Logs must be protected from unauthorized modification and restricted to authorized readers. Do not put passwords, tokens, or secret keys into review notes. HR data and business justifications must also be stored according to defined purpose, access rights, and retention schedules.

At least three dimensions should be tracked separately:

| Metric | Question answered | Limitation |
|---|---|---|
| Data coverage | How many systems and permission types were sufficiently collected? | Cannot be inferred solely from item completion rate |
| Valid decision rate | How many in-scope items were processed by qualified reviewers? | Does not prove changes were executed |
| Verified remediation rate | How many required changes reached the target state? | Must surface errors, overdue items, and open exceptions |

For example, out of 200 items, 180 have valid decisions—a 90% decision rate. Out of 30 items marked for revocation, 24 have verified completion—an 80% verified revocation rate. These two rates cannot substitute for each other; 20 items still lack decisions and 6 revocations remain incomplete.

Denominators must reflect the published scope. Do not drop unowned items, disconnected systems, or hard-to-process decisions just to inflate completion rates.

Signals warranting process quality review include reviewers bulk-approving too quickly, retaining every permission without justification, high counts of overdue revocations, and recurring data source errors across campaigns. These signs warrant investigation, though they do not automatically prove individual decisions are wrong.

## 13. Self-check

1. Why is a list of approved access requests insufficient as the sole source for an access review?
2. When must a direct manager coordinate with an application or data owner?
3. Why is the absence of usage logs insufficient to conclude a permission must be revoked?
4. What must be checked if an assignment changes after the reviewer made a decision?
5. Why might removing one grant source fail to eliminate effective access?
6. What evidence distinguishes "decided to revoke" from "revoked and verified"?

Access reviews maintain permission appropriateness through accountable decisions and follow-through actions. A campaign only yields reliable results when data is clear, reviewers hold proper authority, changes are carried through to verification, and incomplete items remain transparently tracked.
