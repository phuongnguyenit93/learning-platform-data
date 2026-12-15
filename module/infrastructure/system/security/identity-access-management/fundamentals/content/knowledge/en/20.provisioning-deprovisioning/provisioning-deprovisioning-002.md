# Mover process — Adjusting permissions on role changes

## 1. What problem does the mover process solve?

Lan transfers from the purchasing team to the payment control team. Lan still works at the same enterprise and still uses the existing identity, yet the tasks to perform and data to access have changed.

If IAM only adds permissions for the new team, Lan may retain both the permission to edit supplier payment details and the permission to approve disbursements. Those two permissions can create a conflict under the enterprise's control rules.

**Mover process** is the process of evaluating and adjusting accounts, attributes, relationships, and access rights when a subject changes position, duties, or work scope without ending their entire relationship with the organization.

A change can be:

- Transferring departments or project teams.
- Changing job title, direct manager, or accountable unit.
- Changing work location or data scope.
- Taking on a temporary assignment or ending a secondary duty.
- Converting from contractor to employee under the organizational model.
- Changing tenant scope, environment, or required privileges.

In the joiner–mover–leaver model, mover is the phase where work boundaries or permissions change while the subject still maintains an active affiliation. Microsoft uses this categorization in its identity governance lifecycle documentation. [Microsoft — Lifecycle workflows](https://learn.microsoft.com/en-us/entra/id-governance/what-are-lifecycle-workflows)

The goal is not to wipe all permissions and arbitrarily re-grant them. You must transition the user from their current permission state to one matching the new duties, while preserving still-valid relationships and revoking permissions that no longer have a basis.

## 2. Distinguishing mover from joiner and leaver

| Process | Primary change | Core question |
| --- | --- | --- |
| Joiner | Starting an affiliation relationship | Which identity is created or linked, and what initial permissions are granted? |
| Mover | Changing an existing relationship, duty, or scope | Which permissions must be kept, added, removed, or reviewed? |
| Leaver | Ending a required access scope | Which access paths must terminate and when? |

One person can be a mover in one scope and a leaver in another. Lan remains an enterprise employee while leaving project X, so project X access must end while employee portal usage continues.

Do not use the same "disable user" operation for every team transfer. Neither should staying employed by the company serve as a reason to keep all old permissions.

### 2.1. Stable identity is usually preserved

When a user changes roles, many cases still require keeping the same principal and valid links for that person. Creating a new identity solely due to a title change can break history, create duplicate accounts, or sever data relationships.

However, a stable identity does not mean keeping every account and permission intact. It may be necessary to retire an old privileged account or create a new specialized account per architecture.

If changing relationships requires a new account, an explicit linking and revocation procedure is required—never auto-connect via matching display names or emails.

### 2.2. Mover is more than updating a profile

Changing a department in the directory may be only one step. Legacy app permissions, local groups, issued tokens, and resource relationships may remain unchanged.

Conversely, if policies evaluate attributes directly, updating department can alter access immediately when the policy reads the new value. You must understand the impact of every path instead of assuming all permissions reside solely in memberships.

## 3. Why do permissions easily accumulate across multiple transfers?

**Privilege accumulation** is the state where a subject retains permissions from previous assignments while continuing to receive new ones. After several transfers, effective access can far exceed current needs.

Common causes:

| Cause | Consequence |
| --- | --- |
| Only provisioning tasks exist for new access | Old permissions have no revocation path |
| Permissions come from multiple sources | Removing one group leaves direct grants intact |
| Grant reasons or owners are not recorded | Cannot tell which permissions belong to an ended duty |
| Exceptions lack enforced expiration | Temporary permissions become permanent |
| Applications maintain separate roles | Directory changed, but targets did not |
| Checked only at sign-in | Old sessions or tokens continue carrying permissions |
| Multiple consecutive transfers | Stale events can re-apply outdated states |

In the example, Lan holds permission to read the company-wide document repository, edit supplier accounts, and read records for a temporary audit. Upon moving to the payment team, these three permissions have different bases:

- Company-wide employee permission may remain appropriate.
- Supplier editing permission may need removal because the old duty ended.
- Audit access must be evaluated under its separate approval and expiration.

Correct decisions cannot be made solely from the new department name. You must know the grant source, purpose, and scope of each permission.

## 4. Trigger sources and effective timing

A mover flow can be triggered by HR systems, contractor management sources, project changes, or an approved request. The trigger source must hold authority over that type of change.

HR-driven provisioning is a model where HR systems supply source data for the identity lifecycle; Microsoft documentation also describes name, title, and manager updates as account update scenarios. This is an implementation example and does not mean HR governs every permission in every application. [Microsoft — HR-driven provisioning](https://learn.microsoft.com/en-us/entra/identity/app-provisioning/what-is-hr-driven-provisioning)

An internal event might be represented as:

```json
{
  "changeId": "mover-example-002",
  "sourceId": "approved-workforce-source",
  "sourceSubjectId": "worker-145",
  "subjectId": "principal-820",
  "relationshipId": "employment-a",
  "changeVersion": 18,
  "effectiveAt": "2026-12-01T09:00:00+07:00",
  "newContext": {
    "organizationId": "organization-a",
    "departmentId": "payment-control",
    "managerId": "manager-32"
  }
}
```

This is an illustrative application schema, not a standard product format. Fields like `subjectId` must be linked by the system from trusted sources, not accepted arbitrarily from clients and applied to any account.

### 4.1. Event receipt and effective time are two distinct timestamps

A transfer decision may be entered before the start date. IAM can prepare a plan, but should not automatically grant all new permissions upon receipt if policy dictates they take effect at a later time.

Timezones and schedule-change handling must be explicit. A date-only value needs to be interpreted under an organization-wide convention rather than each connector picking a different cutoff.

### 4.2. Events must be re-checked before execution

Decisions can be cancelled or modified before the effective time. A scheduled task must confirm it still corresponds to the currently approved state.

Do not let an old mover plan activate permissions when the subject has already been suspended or the work relationship has ended. Mover, leaver, and suspension paths must have clear coordination rules.

### 4.3. A version number does not replace all checks

Version numbers can help identify newer changes if the source guarantees ordering. Compare only within the source's domain and contract; do not place counters from two different systems side by side as if they shared one sequence.

An HR source also does not automatically have authority to write every permission field. Source scope and mapping policies still require governance.

## 5. Identifying the impacted scope

Mover requires inventorying by subject and changing relationship, not just opening a directory to view one group list.

| Layer | Examples to review |
| --- | --- |
| Accounts and links | Standard accounts, privileged accounts, external sources |
| Groups and roles | Direct groups, nested groups, application-level roles |
| Attributes used as policy inputs | Department, project, manager, location, employment type |
| Direct grants | Document shares, repository permissions, DB permissions |
| Privileges and delegations | Temporary permissions, eligible roles, approval delegations |
| Resource relationships | Project owner, approver, handler group member |
| Sessions and credentials | App sessions, tokens, API keys within the changing scope |
| Out-of-band permissions | Manually managed systems or targets without connectors |

Password changes or MFA re-enrollment are not necessarily required for every role transfer. Base actions on scope changes, policy, and risk level rather than performing unrelated actions simply because a mover event occurred.

### 5.1. Inventorying existing state at the target

The source may indicate what permissions should have been granted, yet the target may differ due to manual changes or sync errors.

Distinguish between:

```text
Source state: approved organizational data.
Desired state: accounts and permissions required by policy.
Observed state: what actually exists at the target.
```

An incomplete inventory is insufficient to generate a plan that removes everything unseen. If a system returns paginated results or partial errors, record that limitation.

### 5.2. Scope based on tenant and resource

Reading reports in tenant A differs from the same permission in tenant B. Modifying one repository differs from modifying all repositories.

When comparing before and after, do not collapse permissions down to a generic role name while stripping scope. If Lan moves from managing project A to project B, the same `project-manager` role name may still require updating resource relationships.

## 6. Classifying permissions to keep, add, remove, and review

A plan can classify permissions into four buckets:

| Decision bucket | Meaning | Example |
| --- | --- | --- |
| Keep | Still justified by current duties or approvals | Employee portal access |
| Add | Needed for new duties and grant conditions met | View payment records in tenant-a |
| Remove | No longer justified or violates policy after transfer | Edit supplier bank info from old duty |
| Review | Missing basis, unclear ownership, or conflict exists | Direct grant from a project outside transfer scope |

Manual permissions do not automatically mean permanent retention. They may require owner confirmation or revocation under applicable rules.

Conversely, do not delete every permission outside the managed workflow merely because the workflow does not know its origin. Process them through authorized scopes and track unresolved items; in particular, never declare a transfer complete if mandatory old permissions remain unrevoked.

A justification for keeping a permission should answer: which permission, which scope, current reason, accountable person or policy, and expiration if any.

## 7. Planning the permission delta

For a fully inventoried set of assignments within the same managed scope, we can express:

```text
Keep   = current ∩ desired.
Remove = current − desired.
Add    = desired − current.
```

This formula is meaningful only when both sets share the same identity and scope model. It does not derive desired state on its own, replace approvals, or prove all permissions were observed.

An assignment needs enough fields to distinguish permissions:

```text
Subject + target application + tenant + entitlement
+ resource scope + permission constraints + grant origin
```

Two permissions sharing the same name but differing in tenant or limits must not be treated as equivalent.

### 7.1. Java illustration of a diff calculator

```java
import java.util.HashSet;
import java.util.Set;

public final class MoverDiffExample {

    record GrantKey(
            String subjectId,
            String targetId,
            String tenantId,
            String entitlement,
            String resourceScope,
            String constraintKey,
            String origin) {}

    record Plan(
            Set<GrantKey> keep,
            Set<GrantKey> revoke,
            Set<GrantKey> grant) {}

    static Plan compare(
            Set<GrantKey> observedOwned,
            Set<GrantKey> desiredOwned) {

        Set<GrantKey> keep = new HashSet<>(observedOwned);
        keep.retainAll(desiredOwned);

        Set<GrantKey> revoke = new HashSet<>(observedOwned);
        revoke.removeAll(desiredOwned);

        Set<GrantKey> grant = new HashSet<>(desiredOwned);
        grant.removeAll(observedOwned);

        return new Plan(
                Set.copyOf(keep),
                Set.copyOf(revoke),
                Set.copyOf(grant));
    }
}
```

The sample assumes data has been validated and normalized. `observedOwned` and `desiredOwned` contain only assignments within the scope managed by the orchestrator.

`constraintKey` represents normalized constraints in the sample model. In real implementations, conditions and limits need sufficiently clear structure; do not use a vague label to gloss over differences.

The function does not call target applications or decide execution ordering. Nor does it evaluate separation-of-duties conflicts, effective timing, or access via resource relationships. Those belong to other steps of mover.

### 7.2. Removing one grant source may not remove effective access

Lan holds report-reading rights through both a department group and an independent audit approval. When the department-based grant is removed, read access may still validly persist via the audit approval.

Conversely, if the goal requires Lan to lose supplier-editing rights, removing one group is not enough when another direct role still provides the same capability.

Distinguish between:

- **Assignment:** a grant record tied to a specific basis.
- **Effective access:** the final outcome after evaluating all grant paths, conditions, and policies.

A target system might not store granular grant origins. In that case, the governance layer needs a proper link ledger and aggregation logic before adding or removing permissions at the target. Do not delete a membership still required by another basis just because one source expired.

### 7.3. ABAC cannot always be expressed as a finite assignment list

If access depends on user and resource attributes at request time, changing `department` can alter many authorization decisions without generating per-permission removal jobs.

NIST describes ABAC as evaluating attributes of subjects, objects, operations, and potentially the environment against policies. Therefore, mover must consider the impact on data serving as policy inputs, not only static grants. [NIST SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final)

## 8. Conflict checking and verifying grant bases

A plan to add new permissions may be valid in isolation yet create a conflict with old permissions.

Example enterprise policy:

```text
A subject must not simultaneously:
  edit supplier bank details
  and approve payments for the related scope.
```

This is an example of separation of duties. Effective permission combinations must be checked, including indirect permissions or grants spanning multiple applications.

### 8.1. The new manager does not necessarily own all resources

The new manager may confirm a business need without having authority to grant access to finance systems or another unit's data.

The process must define the roles of managers, application owners, data owners, and automated policies. Standard permissions may be granted by rule; sensitive permissions may require a separate review step.

Do not turn every mover into a chain of manual approvals if policies are already clear. Neither should you skip justification for special permissions merely because the event originated from HR.

### 8.2. Approvals bind to content and timing

An approval should specify the permissions, scope, conditions, and accepted plan. If the plan changes significantly, do not reuse an old approval as if the content remained identical.

For example, a manager approving read access in `tenant-a` does not mean approving platform-wide approval rights. An event changing tenant or role must be re-evaluated according to its impacted scope.

### 8.3. Transition exceptions must be governed

Lan may need read access to old records for a few days for handover. An exception requires:

- Specific need and resources.
- Minimum permission level needed for handover.
- Authorized person or policy granting approval.
- Start and end timestamps.
- Verifiable expiration or revocation mechanism.
- Verification that no prohibited permission combination is created.

Writing an expiration date into a ticket does not make permissions vanish on its own. An actual task or target mechanism must enforce the condition.

## 9. Choosing the order of granting and revoking

There is no single correct order for every change. Both overlapping-privilege risk and work-disruption risk must be weighed together.

| Strategy | Potentially suitable when | What must be controlled |
| --- | --- | --- |
| Revoke first, verify, then grant | Old–new combination is prohibited or old access lost its basis | Temporary access gap and appropriate recovery tasks |
| Grant first, then revoke | Approved overlap is acceptable | Overlap duration and confirmation of actual revocation |
| Transition by dependency group | Permissions must be coordinated per application or function | Intermediate states and conditions to enable functions |
| Scoped handover access | Only a subset of old access is needed briefly | Scope, privilege level, expiration, and conflicts |

### 9.1. Mandatory revoke-first example

If Lan must not simultaneously edit supplier bank details and approve payments, the workflow must verify that the old edit permission is no longer effective before enabling the new approval permission.

A response saying "group removal request accepted" is insufficient for this condition. Direct roles or application sessions holding the old role might still exist.

If the legacy system fails, the conflicting new permission must not be granted automatically just so the workflow gets labeled complete. Keep a pending state and follow a policy-defined resolution path.

### 9.2. Do not falsify authoritative source data to control cutover

Some dynamic policies read `department` directly. If changing that attribute takes immediate effect, the plan must account for it.

A preparation-versus-effective state model or a temporary enforcement-point control by design may be needed. Do not deliberately record the wrong department in HR just to delay one application without proper data-ownership governance.

### 9.3. Prepared permissions differ from effective permissions

Systems may prepare accounts or configurations while keeping permissions inactive until the cutover mark. Know whether the tools actually support this.

Do not treat a `pending` field in a workflow as proof that target permissions are inactive. Check the state actually enforced by the target service.

## 10. Workflow and per-target state

A general flow:

```mermaid
flowchart TD
    A["Receive change from approved source"] --> B["Link subject and check version"]
    B --> C["Inventory current permissions and relationships"]
    C --> D["Compute desired state and delta"]
    D --> E["Check conflicts, basis, and effective schedule"]
    E --> F["Execute in selected order"]
    F --> G["Read back and verify effective access"]
    G --> H["Complete scope or hold in action-required state"]
```

An illustrative internal state set:

```text
RECEIVED -> PLANNED -> READY -> APPLYING -> VERIFYING -> COMPLETED

Branches to manage:
  WAITING_FOR_EFFECTIVE_TIME
  REVIEW_REQUIRED
  RETRY_REQUIRED
  PARTIALLY_APPLIED
  SUPERSEDED
  CANCELLED
```

State names are sample conventions, not a universal standard. Define exact conditions for each state rather than merely displaying labels.

A per-target record might look like:

```json
{
  "changeId": "mover-example-002",
  "planVersion": 3,
  "targetId": "supplier-portal",
  "subjectId": "principal-820",
  "operation": "REVOKE_OLD_DUTY",
  "desiredState": "NO_SUPPLIER_BANK_EDIT",
  "observedState": "SUPPLIER_BANK_EDIT_PRESENT",
  "state": "RETRY_REQUIRED",
  "lastObservationRef": "observation-example-71"
}
```

This sample shows the removal decision exists, but the actual permission has not yet reached the target state. Mover should not be reported complete system-wide while a mandatory condition remains in this state.

### 10.1. SCIM is an update mechanism, not an organization-wide transaction

A connector may use SCIM to update attributes or memberships. RFC 7644 specifies atomicity for a single PATCH request on the corresponding resource; that does not turn multiple requests across multiple applications into a single distributed transaction. [IETF — RFC 7644, section 3.5.2](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.5.2)

If the target supports versioning, conditional mechanisms like `If-Match` can prevent overwriting a changed version. When the condition no longer matches, read back and re-evaluate instead of forcing writes under an outdated plan. [IETF — RFC 7644, section 3.14](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.14)

Membership updates must follow the target's actual schema and capabilities. Do not assume every group field on a user profile is writable.

## 11. Handling duplicates, partial errors, and concurrent changes

### 11.1. Events or requests may arrive multiple times

Re-delivering the same event should not create duplicate accounts or unnecessary grants. Maintain correlation keys for the change and verify actual state.

Deduplication keys must fit the operation, target, subject, and plan version. Using only a user ID for all movers can cause a new change to be mistaken for a duplicate of an old one.

### 11.2. Timeouts do not prove target failure

The target may have removed the permission while the response was lost. Before retrying an operation with potential duplicate side effects, the connector must reconcile or use safe retry mechanisms supported by the target.

Do not mark success upon merely sending a request. Neither should you automatically undo an achieved step solely because a subsequent step timed out.

### 11.3. Rollbacks must pass authorization checks

Failure of a new provisioning plan does not permit blindly restoring all old permissions. Some old permissions have lost their basis or would conflict with new permissions already applied.

Recovery options include continuing toward desired state, narrowing access while awaiting resolution, or executing an approved compensation plan. Do not treat "rollback" as blindly restoring all pre-mover permissions.

### 11.4. The source has a newer change

Lan might be reassigned again or the initial decision cancelled. A slow job must recognize that its plan has been superseded.

Before sensitive tasks, verify the plan is still current, subject eligibility, and target state. If an active leaver or suspension workflow exists, mover must never re-activate the account to continue granting permissions.

If the target runs asynchronous tasks, cancelling the source workflow does not necessarily stop them. Track and reconcile outcomes of already-dispatched work.

### 11.5. Insufficient data to build a plan

When inventory fails or the policy source is unavailable, explicitly record the unknown portion. Do not use an error-induced empty permission set to revoke everything, or an unverified desired set to grant new permissions.

Independent parts with sufficient basis may proceed if the design allows, while preserving cross-part constraints. Do not split processing in ways that inadvertently bypass global conflict checks.

## 12. Sessions, tokens, and credentials

Updating groups or roles may not immediately alter permissions on in-flight requests. A token or session may hold claims captured before mover took effect.

For each path, determine:

- Are permissions read live or copied into the session?
- Are tokens checked against current state?
- How are permission caches refreshed or invalidated?
- How are privileged sessions, DB connections, or long-lived admin sessions handled?
- Which standalone credentials must be revoked or transferred?

RFC 7009 describes OAuth token revocation; its effect on related tokens depends on authorization server policy and support. Updating groups does not automatically invoke this mechanism or ensure every resource server knows about the change. [IETF — RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html)

Introspection allows resource servers to query token state and metadata in deployments using it. It is not guaranteed to exist in every application; cached introspection results must also be factored into revocation latency. [IETF — RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html)

### 12.1. Shared or previously known credentials

If a role-changer previously knew a shared secret, merely removing their name from the owner list does not stop that secret from being usable.

Depending on the case, rotate, revoke, or migrate to individual identities. Coordinate with active consumers to preserve planned availability.

Do not rotate every secret across the entire organization for every mover. Identify which credentials fall within lost access scopes and which mechanisms genuinely block continued use.

### 12.2. Verify against both old and new sessions

A new sign-in test does not prove an old session lost access. For sensitive operations, verify the access paths the user actually held prior to the transition.

Revocation targets must be measured from the defined cutoff until mandatory paths reach desired state, not merely until a membership update request is accepted.

## 13. End-to-end example: from purchasing to payment control

Lan works in `tenant-a`. On the role-change date, the system observes the following permissions:

| Current permission | Basis | Decision in example |
| --- | --- | --- |
| Read employee portal | Baseline employee permission | Keep |
| Create purchase requests for old unit | Purchasing duty | Remove at transition time |
| Edit supplier bank details | Old business group | Remove and verify before opening approval rights |
| Read quarterly audit records | Still-valid independent approval | Review scope and expiration; do not auto-remove solely due to team move |
| Read reports for a closed project | Direct grant without current basis | Send to review |
| Approve payments | Not yet held | Grant after preconditions met and conflicts cleared |

These permissions and decisions are illustrative data for a hypothetical enterprise policy.

### 13.1. Preparation

An authoritative source confirms Lan transfers effective at 09:00. The orchestrator identifies the right principal and relationship, reads current target permissions, and creates a plan version.

The payment process owner confirms the new scope. The audit approval is evaluated on its own basis; do not assume all old project permissions belong to purchasing duties.

The plan requires that Lan cannot simultaneously edit supplier bank details and approve payments within the related scope.

### 13.2. At transition time

The orchestrator verifies the decision remains valid and Lan is neither suspended nor terminated. It dispatches purchasing permission removal in the planned sequence.

The purchasing system confirms request-creation access is gone. However, the supplier system errors out, so bank-detail edit removal is not yet verified.

The correct state is incomplete transition for that mandatory condition. The conflicting approval permission remains withheld.

### 13.3. Target recovers

The connector reads back and discovers the removal actually succeeded before the response was lost. It verifies effective access, checks other grant paths, and proceeds with the still-current remainder of the plan.

If the permission still persists via a direct role, the workflow must not treat the goal as met merely because the old group membership is gone. Resolve that direct role within authorized scope.

### 13.4. Granting new permissions

Once conflict conditions are cleared, the system grants new permissions per approved scope and constraints. Application checks confirm Lan can perform appropriate actions without crossing tenants or limits.

If the plan only grants approval-request capabilities, do not test using a real payment outside rehearsal scope. Test data and methods must avoid unintended business side effects.

### 13.5. Completion

The workflow records per-target outcomes, permissions kept under separate bases, revoked permissions, and resolved review items against completion criteria.

If a valid handover exception remains, reports must state it explicitly alongside its expiration enforcement. Never hide an exception under an "all old permissions removed" label.

## 14. Handing over resources, tasks, and workload identities

Mover does not involve only one person's permission list. That person may be the owner or accountable party for other objects.

Examples:

- Owner of a group or access package.
- Approver for pending requests.
- Owner of an integration application.
- Accountable party for a service account.
- Owner of a repository, dashboard, or scheduled job.
- Recipient of alerts and access renewal prompts.

Removing permissions without transferring responsibilities can leave unmanaged resources or stalled approval queues.

### 14.1. Transferring responsibility does not transfer all personal permissions

The person taking over a project must be granted permissions under appropriate bases and scope. Do not copy all permissions of the departing person to the incoming one as a shortcut handover.

Nor should personal accounts be shared or old passwords handed over. Maintaining history and ownership requires governance mechanisms, not eroding individual identity accountability.

### 14.2. Workloads have their own lifecycles

Lan changing teams does not mean services Lan managed must stop running. Transfer responsibility to an appropriate person or group, review Lan's admin access, and check secrets Lan could previously use.

If a workload itself changes environment, scope, or owner, a principled access-adjustment process may apply. However, evidence sources and authentication methods for workloads differ from HR transfer events.

### 14.3. Business data is not automatically deleted

Revoking permissions of a role-changer does not mean deleting transactions, documents, or history they created. Separate data retention and resource management policies are needed.

Ownership transfers must preserve accurate historical attribution; do not rewrite the author of past transactions simply to reflect who took over the work.

## 15. Mover variants

### 15.1. Holding multiple concurrent roles

One person may hold two valid assignments simultaneously. When one assignment ends, only permissions losing their basis are removed; shared permissions still required by the other assignment may be kept.

Maintain grant bases per assignment or an equivalent aggregation model. A single role label on a user may be insufficient to represent multiple simultaneous relationships.

Even when both assignments are approved, the combined permission set must still pass conflict checks.

### 15.2. Temporary reassignments

Temporary permissions need end timestamps and handling rules if extended or cancelled. Upon expiration, do not blindly revert to all prior permissions.

Work status may have changed during the temporary assignment. When it ends, recompute desired state from current data and policy rather than replaying an old permission snapshot.

### 15.3. Changing tenants or legal entities

This boundary may require stricter workflows than changing teams within one tenant. Review accounts, links, data permissions, and responsibilities across each domain.

Do not transfer cross-tenant permissions and data solely because it is the same human. One principal may require independent relationships or a governed migration workflow.

### 15.4. Converting from contractor to employee

Verify it is the same person, how old and new relationships take effect, and which accounts are kept or retired. Do not automatically retain all contractor permissions as baseline employee access.

If policy requires creating a different account, preserve valid links and handle the old account. Do not auto-connect via matching name or email and carry over existing access.

## 16. Completion evidence and measurement

A workflow finishing its task list has not necessarily achieved the desired permission state. Outcome-based completion criteria are needed.

A scope may be considered complete when:

1. The current transition decision is accurately identified.
2. Mandatory changes are confirmed at targets.
3. Old permissions requiring revocation are no longer effective on defined paths.
4. New permissions meet granted scope and constraints.
5. Conflicts and review items are resolved per policy.
6. Valid exceptions are recorded with enforced lifecycles.
7. Handover-scoped resource responsibilities are addressed.

### 16.1. Timestamps to distinguish

```text
Time source recorded the change
Time IAM received the change
Business effective time
Time request was sent to target
Time target confirmed state
Time mandatory access paths reached target state
```

Business latency must be measured against appropriate milestones. Receiving a plan a week before transfer does not mean the system revoked slowly by a week; however, finishing revocation long after effective time may still breach targets.

### 16.2. Decision logs

Useful fields include:

- `ChangeId`, `planVersion`, subject, and changing relationship.
- Source and data version used.
- Policy or mapping that produced the desired state.
- Kept, added, removed, and reviewed permissions with reasons.
- Scoped approver or approval mechanism.
- Operation outcomes and actual observations at each target.
- Exceptions, expirations, and subsequent revocation results.
- Errors, retries, and superseded plans.

Passwords, tokens, or complete HR profiles need not be logged in every event. Audit data must still have restricted and governed read access.

### 16.3. Meaningful metrics

| Metric | What it reveals |
| --- | --- |
| Revocation latency for mandatory old access | Window of continued access after old duty expired |
| Rate of targets drifting from desired state | Work not truly finished |
| Permissions without clear basis or owner | Governance debt that can accumulate |
| Overdue unremoved exceptions | Temporary access persisting outside plan |
| Re-grants caused by stale events | Ordering bugs or missing current-plan checks |
| Gap between reported state and effective access | Limitations in verification or connectors |
| Processing time for review items | Bottlenecks in decision workflows |

Speed of granting new permissions should not be the sole metric. A system that grants very fast while retaining every old permission makes movers convenient at the cost of escalating privilege accumulation.

## 17. Mover test matrix

The table below is a test design, not execution results from a deployed system:

| Case | Result to verify |
| --- | --- |
| Normal team transfer | Receives needed new permissions and loses baseless old ones |
| Still-valid baseline permissions | Not deleted merely for not belonging to the old group |
| Permission from two grant sources | Removing one basis does not drop the other still-approved basis |
| Old permission persists via direct role | Not reported revoked solely because group membership was removed |
| Old–new conflict exists | Prohibited combination is not opened during transition |
| Handover exception exists | Correct scope, duration, and expiration mechanism |
| Re-delivered event | No duplicate grants or accounts created |
| Timeout after target succeeded | Reconciles and continues properly without blind compensation |
| One target fails | Preserves partial-failure state and dependency constraints |
| Decision changes before effective date | Superseded plan is not applied |
| Leaver arrives during running mover | Does not reactivate or keep granting under stale plan |
| Two consecutive changes | Final outcome matches current decision |
| Access changes via ABAC | Attributes and policy decisions update per target |
| Old sessions and tokens | Do not retain access beyond revocation requirements |
| Same permission name in another tenant | Scopes are not mixed |
| Resources need handover | Accountability transfers without sharing personal accounts |
| Target lacks an API | Manual execution evidence and verification follow governed process |
| Temporary assignment ends | Recomputes current access rather than blindly restoring old snapshot |

Test both allow and deny outcomes. A user able to use a new function does not prove the old function was removed.

A denial caused by an app outage also does not prove proper revocation. Tests must provide evidence of the decision layer and corresponding resource state.

## 18. Governing automation and connector scope

Automation can affect many permissions from a single attribute change. Both data sources and transformation logic must be controlled.

Notable administrative privileges:

| Change privilege | Potential impact |
| --- | --- |
| Edit source attributes | Alters role sets or scopes computed by policy |
| Edit department–permission mappings | Grants or revokes permissions for many people |
| Edit connector scope | Impacts other applications or tenants |
| Alter ordering constraints | Permits prohibited old–new combinations |
| Skip verification steps | Reports success even when targets have not converged |
| Extend exceptions or expirations | Prolongs access from ended duties |

Connector accounts need enough access for assigned operations, not blanket admin over every target by default. If a part requires manual handling, assign an owner and evidence requirement rather than granting automation broad permissions to "self-fix all errors."

After workflow completion, periodic reconciliation can still detect manually added permissions or drifted states. Reconciliation does not replace getting the transition right at transfer time, but adds drift-detection capability.

Permission rules must be version-managed. When policies change, know which plans were computed under old versions and when re-planning is required.

## 19. Analysis exercises

### Scenario 1: Granting only new group permissions

Every time an employee changes teams, IAM adds the new group without removing old ones. After three moves, the employee holds development, deployment, and audit control permissions.

**Analysis:** The process only handles grants without basis-driven keep/remove decisions. Effective access must be inventoried, provenance managed, and desired state computed for current duties.

### Scenario 2: Group removed, but permission remains

The workflow removed purchasing membership. Lan can still edit supplier details because a direct role was granted inside the application.

**Analysis:** The removed assignment was not the only grant path. Completion criteria must examine effective access and resolve the direct role within authorized scope.

### Scenario 3: Granting new access before removing conflicting access

The system grants payment approval immediately, while supplier-edit removal is queued for retry due to a target failure.

**Analysis:** The plan creates a prohibited permission combination during transition. Ordering and verification preconditions are needed before opening new access; target errors must hold the state for policy-compliant resolution.

### Scenario 4: Stale mover event arrives after leaver

A transfer event is delayed. By the time it processes, the work relationship has ended, yet the workflow re-enables the account to assign the new role.

**Analysis:** The workflow lacks current-state checks and lifecycle-process coordination. Mover events must never override active suspensions or terminations.

### Scenario 5: Temporary assignment ends and restores from snapshot

An employee takes a two-month temporary assignment. During that period, initial permissions changed due to an incident, yet upon ending the temporary duty the system restores the original snapshot.

**Analysis:** A historical snapshot was used instead of current permission state. Recompute bases and policy at end time rather than resurrecting revoked access.

### Scenario 6: Old session still retains deployment capability

Directory removed the deployment group. The employee still uses a previously created admin session to perform deployments.

**Analysis:** The revocation path only updated source data without addressing active sessions holding permissions. Review session architecture, caches, and enforcement mechanisms to meet revocation goals on that access path.

## 20. What learners should be able to do

Learners should be able to describe mover as a permission-state transition with authoritative sources, bases, timing, and completion evidence. Distinguish profile updates, assignment removals, and loss of effective access.

When designing a plan, specify which permissions are kept, added, removed, or reviewed; which constraints govern ordering; and what happens on target errors, duplicate events, or changed decisions.

A solid mover process enables users to perform new duties without accumulating permissions from every past role, while preserving identity, still-valid relationships, and full process traceability.
