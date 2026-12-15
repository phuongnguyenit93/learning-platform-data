# Provisioning failure

## 1. What is provisioning failure?

**Provisioning failure** is a situation where the process of creating, updating, or revoking accounts and access rights fails to bring a target system to the requested state, or lacks sufficient evidence to confirm that state.

In IAM, provisioning is more than creating a user row. A single request can involve multiple changes: linking an identity to an application account, setting active status, updating attributes, adding groups, and assigning roles. When a user switches departments or leaves, the same orchestration mechanism must also remove invalid permissions.

Thus, a successful API call is insufficient to conclude an entire request succeeded. Conversely, a timeout error does not prove the target system changed nothing.

Three failure patterns must be distinguished:

| Failure pattern | Example | What must be determined |
|---|---|---|
| Change not executed | Connector fails to authenticate with app | Cause blocking the operation and connector permissions |
| Change only partially completed | Account created but group not yet added | Which parts took effect and which remain missing |
| Outcome undetermined | App received command but response was lost | Real state at the target before deciding to resend |

The core problem is managing the gap between **authoritative desired state** and **observed state**, while avoiding over-provisioning during recovery.

## 2. Why is provisioning failure a security issue?

An account creation failure usually surfaces quickly because the new employee cannot sign in. A revocation failure can attract less notice: the user continues exercising old permissions while the orchestrator merely logs a failed job.

Impacts depend on the change direction:

- **Missing required permissions:** users cannot work, resorting to manual grants or shared accounts.
- **Excess permissions:** role-changers retain old groups, expired accounts stay active, or privileges are granted without approval.
- **Wrong recipient receives access:** matching rules confuse two people with the same name or reuse a former employee's email address.
- **Lack of verifiability:** job reports success without evidence the app applied the change.
- **Data loss or disruption:** recovery deletes an account that already existed prior to the job.

Least privilege must hold during both normal operation and failures. Never fix an account-provisioning error by granting broad admin roles, skipping approval checks, or disabling authentication controls.

However, leaving everything as-is is not always safe either. When a revocation request fails, letting the account stay active prolongs exposure. Workflows need approved access-containment measures, clear owners, and execution evidence.

## 3. Identifying failure points in the processing chain

A typical provisioning chain can be described as:

```text
Authoritative identity source
    → Determine change and lifecycle version
    → Compute desired permission state
    → Check approvals and policy
    → Create job and enqueue
    → Connector dispatches change
    → Target system applies
    → Read back and compare
    → Record completion
```

Each segment has its own failure modes.

### Data sources and events

HR data may lack a stable identifier, miss an effective date, or carry an obsolete department code. Events may arrive late, duplicated, or out of order.

If a stale "move to sales group" event processes after a "termination" event, the system may accidentally re-grant permissions. Thus, knowing an event was never processed before is insufficient; you must verify it still matches current lifecycle state.

### Policy and approvals

Valid data does not mean the user is eligible for access. Policies may require manager approval, separation-of-duties checks, or privilege time bounds.

Missing approval is not a network error to retry until it passes. It is a business precondition requiring proper workflow handling.

### Orchestration and connectors

Jobs can stall in queues, lose API permissions, use expired secrets, or send attribute formats rejected by target systems.

A connector may also be able to read accounts without permission to manage groups. Passing a connection health check does not prove the connector has enough authority for every mutation type.

### Target systems and verification

Applications may lack licenses, enforce rate limits, be under maintenance, or apply changes asynchronously. Groups updated in an identity store may also not become immediately visible to every authorization enforcer.

Separate:

1. Request accepted.
2. Account and permissions recorded at target.
3. Access state requiring control has taken effect within verification scope.

Not every system allows observing the third level directly. Where it does not, explicitly record evidence limits rather than calling every success response "all access revoked."

## 4. Classifying errors to decide actions

Never use one blanket retry policy for every error.

| Error category | Examples | Handling direction |
|---|---|---|
| Transient | Short network drop, service temporarily unavailable | Bounded retry with backoff and load control |
| Capacity / throttling | Target rate-limiting or overloaded queue | Lower concurrency; honor target-provided retry delays |
| Data or mapping | Missing mandatory attribute, non-existent role ID | Fix authoritative data or config, then re-process |
| Connector auth or authz | Expired credentials, connector lacks group-management rights | Fix config, secrets, or permission scope; avoid infinite retries before fixing |
| Policy or approval | Privileged request unapproved | Block grant and route to right owner |
| Identity conflict | Same-name account not proven to be same person | Investigate correlation; never auto-merge identities |
| Outcome undetermined | Timeout after sending create command | Read back by stable identifier before resending |
| Stale / obsolete request | Grant job from version prior to termination | Mark superseded; recompute from current state |

Target error messages are only signals. The same symptom "group not found" might mean a deleted group, misconfiguration, insufficient read permissions, or unsynced changes. Cross-check operation context and observability before choosing a fix.

Automated retries after configuration fixes need a gate: confirm the root cause is fixed, verify the request remains valid, and only then resume eligible jobs.

## 5. Evidence-based detection and diagnosis

### Monitor both visible errors and silent failures

Monitoring only connector exceptions misses many cases: jobs never created, events never enqueued, jobs stuck running indefinitely, or jobs falsely reporting success.

Comprehensive detection usually combines:

- Outcomes of individual operations and steps within each job.
- Age of pending jobs, especially revocation jobs.
- Latency from effective date until target state verification.
- Discrepancies surfaced via periodic reconciliation.
- Reports from users or application owners.

"Zero logged errors" is meaningful only when the system also knows which requests ought to exist and complete.

### Diagnostic checklist

When taking an incident, answer sequentially:

1. Which identity, target system, and change are impacted?
2. What state does the authoritative source currently require?
3. Which lifecycle version does the request belong to—is it valid or superseded?
4. Which steps completed, which failed, and which have unknown outcomes?
5. What accounts, groups, and roles currently exist at the target?
6. Does the failure affect one person, one operation type, or the whole connector?
7. Is access missing or excessive, and how sensitive is it?
8. Is another person or system concurrently modifying the same object?

These questions prevent two common dangerous reactions: re-running an entire job blindly without knowing what succeeded, or manually patching the target without updating reconciliation.

### Information to record

An orchestration record should suffice to correlate runs:

```text
operationId: op-5241
subjectId: person-183
targetSystem: expense-app
lifecycleRevision: 28
desiredStateRevision: 42
action: ensure-membership
entitlementId: expense-submit
state: OUTCOME_UNKNOWN
attempt: 2
correlationId: trace-9c31
nextAction: read-target-state
```

This is an illustrative operational model, not a mandatory product schema.

Never log passwords, access tokens, refresh tokens, secret keys, or full payloads containing personal data. Logs and readback evidence also need access controls, retention limits, and appropriate granularity. Store only identifiers, deltas, and details required for investigation.

## 6. Timeouts, idempotency, and duplicate-creation risk

Suppose a connector sends an account creation command. The application creates the account, yet the response drops. The connector times out and resends the create command without checking.

If the target lacks suitable deduplication, the system can create two accounts. Worse, the connector might mistakenly bind to an existing same-named account and grant access to the wrong principal.

### Timeouts must be treated as unknown outcomes

After a timeout, the safe inference is:

> It is unknown whether the operation took effect; state must be verified before deciding the next action.

Readback should rely on stable linking identifiers between source identity and target account. Emails and display names can change, recycle, or collide, so never treat them by default as proof two accounts belong to the same person.

If the target cannot be observed, hold the unknown state and route appropriately. Never turn absence of evidence into a conclusion of "not created."

### Designing safely repeatable operations

Idempotency means re-processing the same intent causes no effects beyond that intent. For example, "ensure account is a member of group A" can inspect state and leave it unchanged if the relationship already exists.

Common techniques include:

- Persisting a durable operation ID before dispatching commands.
- Sending the same deduplication key across retries of the same operation if supported by the target.
- Separating operation identity from attempt count.
- Reading back target state and verifying identity linkage.
- Using version checks or preconditions if supported by the target.
- Recording each completed step so unnecessary side effects do not repeat.

Not every API supports idempotency keys, and sending the same key string guarantees nothing if the target ignores it. Deduplication stores may also have retention limits; recovery flows must respect actual target constraints.

A new intent change—such as switching to another role—must be distinguished from retrying an old intent.

## 7. Controlled retries and job state management

### Do not retry infinitely

Retries help transient errors yet worsen outages if all workers resend simultaneously. A sound policy defines:

- Which error classes trigger automatic retries.
- Maximum attempt count or total retry duration.
- Exponential backoff intervals and maximum caps.
- Jitter on retry schedules to prevent load spikes.
- Concurrency caps per target system.
- Stop conditions, alerting, and owner escalation.

An illustrative exponential backoff formula:

```text
current_cap = min(max_delay, base_delay × 2^failure_count)
wait_time   = random_value_in_range(0, current_cap)
```

Parameters must fit target capacity, operational needs, and risk; formulas do not replace that judgment. When targets supply `Retry-After` guidance, feed it into scheduling decisions.

When auth errors hit an entire connector or a target suffers widespread outages, circuit breakers can pause further dispatch. Requests must still stay tracked and alerted; pausing dispatch does not clear errors from the system.

### States must reflect reality

An illustrative state model:

```text
PENDING → RUNNING → VERIFYING → COMPLETED
              │          │
              │          └→ RETRY_WAIT or MANUAL_REQUIRED
              ├→ OUTCOME_UNKNOWN → VERIFYING
              ├→ RETRY_WAIT → RUNNING
              └→ BLOCKED

Any incomplete job:
    if intent is no longer valid → SUPERSEDED
```

State semantics must be clear:

- `COMPLETED`: postconditions verified within defined scope.
- `OUTCOME_UNKNOWN`: insufficient evidence regarding operation effect.
- `RETRY_WAIT`: retry decided and next run scheduled.
- `BLOCKED`: requires fixing data, policy, or configuration preconditions.
- `MANUAL_REQUIRED`: cannot conclude or recover safely via automation.
- `SUPERSEDED`: old job replaced by newer intent; must not continue granting access under this job.

Do not lump every case into one `FAILED` state leaving operators to guess the next step. Every incomplete job needs a reason, next action, and owner once automated handling caps out.

### Preventing actions from stale workers

If a worker disconnects, its job may be reassigned while the old worker keeps running. Orchestrator locks reduce collisions without stopping an already-dispatched target request.

Combine job leases or ownership with version checks, idempotency, and target preconditions where available. Before every grant mutation, re-verify current intent remains valid. When targets lack concurrent-update protections, acknowledge the race window and rely on serialized coordination plus post-action reconciliation.

## 8. Partial failures: resume forward or compensate?

Multi-step provisioning spans independent systems, so you cannot assume all steps sit inside one atomic transaction.

Example:

```text
Step 1: Create account                    → succeeded
Step 2: Assign license                    → succeeded
Step 3: Add group expense-submit          → failed
Step 4: Read back permissions and close   → not yet run
```

Two main recovery paths exist.

**Proceed toward desired state:** retain succeeded changes and retry missing parts. Suitable when intent remains valid, interim state is acceptable, and each step is verifiable.

**Controlled compensation:** execute new actions to reduce or reverse created effects. For instance, disabling a newly created account if policy requires accounts stay disabled until approvals and permission setup finish.

Compensation does not mean "guaranteed rollback." Compensation actions themselves can fail and require tracking and verification.

### Never reverse changes beyond ownership

Before compensating, determine:

- Whether the account or permission existed prior to the job.
- Exactly what this job created or modified.
- Whether other valid changes occurred afterward.
- Whether deletion impacts business data or retention policies.
- Which privilege-reduction actions are authorized in that situation.

Do not delete an entire account just because group addition failed if that account existed beforehand. Do not strip group memberships on the assumption this job just added them, since another valid flow might have granted them.

For revocation tasks, reverting to a higher-privilege state generally increases risk. If removing group A succeeded while group B failed, never re-add group A merely for "consistency." Continue removing remaining access and apply authorized containment controls.

## 9. Deprovisioning failures require dedicated priority

Though often sharing connectors and queues, failed provisioning and failed deprovisioning carry asymmetric consequences.

When someone leaves, disabling the account at the identity provider may block some new SSO logins. That alone does not prove all access to target apps stopped. Apps may still retain active sessions, local logins, API keys, or standalone auth mechanisms.

A revocation request must identify relevant access paths based on actual architecture:

| Component | Evidence to seek |
|---|---|
| Target account | Active or disabled status on the right identity |
| Groups and roles | Invalid permissions removed |
| App sessions | Session termination or expiration applied within supported scope |
| Managed tokens and keys | Revocation or expiration applied and verified |
| Alternative login methods | Non-SSO paths checked per policy |

Not all tokens or sessions revoke instantaneously. For items unrevocable directly, record remaining lifetimes, available containment measures, and residual risk.

Incident handling order might include: assess privilege level and effective time; apply permitted containment; prioritize fixing connectors or acting directly at targets; re-verify; preserve evidence and close once criteria pass.

Manual actions must be logged in tracking systems and reconciled afterward. If disabled only at the target while sync still considers desired state "active," the next sync cycle may flip the account back on.

## 10. Reconciliation to catch remaining discrepancies

Retries handle known requests. **Reconciliation** discovers discrepancies between desired state and observed state, even when no failed jobs were recorded.

Common discrepancies include:

- Accounts needed but not created.
- Accounts duplicated or unlinked from source identities.
- Users retaining roles from prior departments.
- Accounts expected to be disabled remaining active.
- Permissions granted directly outside workflows.
- Jobs reporting success while changes are absent at targets.

Safe reconciliation requires an authoritative source defining desired state. Never use stale snapshots to automatically overwrite newer valid changes.

A reconciliation pass should:

1. Establish timestamp, version, and source data scope.
2. Collect target state with known completeness and lag.
3. Correlate using trustworthy identity links.
4. Classify discrepancies and evaluate change ownership.
5. Auto-remediate cases permitted by approved policy.
6. Route ambiguous cases to manual investigation.
7. Read back to verify remediation outcomes.

If target read permissions are restricted, a returned list missing a group does not prove the user is absent from that group. Incomplete observation sources must never trigger mass creations or permission deletions.

Valid exceptions, such as time-bound emergency privileges, must be modeled in the decision model or exception workflow. Never suppress discrepancies indefinitely merely because of a note saying "handled manually."

## 11. End-to-end example: department move followed by exit

Lan holds an account in the expense management app. Moving from support to sales requires removing `support-expense` and adding `sales-expense`.

| Time | Event or outcome | Decision to make |
|---|---|---|
| T1 | Receive department change, lifecycle version 51 | Compute permission state and create authorized actions |
| T2 | Remove `support-expense` succeeds | Record step completion; avoid unnecessary rerun |
| T3 | Add `sales-expense` times out | Mark unknown outcome and read back |
| T4 | Before verification finishes, receive exit notice version 52 | Block continuing grant intent from version 51; create revocation request |
| T5 | Readback reveals `sales-expense` was added at T3 | Revoke per version 52; do not treat old job as "did nothing" |
| T6 | Disable account and check related access paths | Verify postconditions; record exactly what was checked |

This example demonstrates three independent requirements:

**Deduplication:** do not grant access multiple times just because a response dropped.

**Lifecycle ordering:** old jobs must not keep granting permissions after newer intent supersedes them.

**State verification and true remediation:** marking the old job `SUPERSEDED` does not erase effects that already landed at the target. Revocation must still clean up existing permissions.

A conceptually simple orchestrator might follow this logic:

```text
process(job):
    check_ownership(job)
    intent = read_current_desired_state(job.subject)

    if job no longer matches intent:
        mark_SUPERSEDED(job)
        ensure_reconciliation_request_for_current_intent
        return

    observed = read_target_state(job.subject)

    if observed is insufficient to conclude:
        record_OUTCOME_UNKNOWN_and_next_action(job)
        return

    if postconditions are satisfied:
        record_COMPLETED_with_evidence(job)
        return

    compute_remaining_changes
    recheck_version_and_authority_before_write
    execute_operation_with_appropriate_idempotency
    read_back_and_classify_result
    update_state_or_escalate_to_owner
```

This pseudocode illustrates decision logic, not a cross-system atomic algorithm. In real deployments, intent changes and in-flight target requests can interleave; version checks, concurrency control, and post-operation reconciliation remain necessary.

## 12. Operations, accountability, and incident closure criteria

### Assigning responsibility

An incident may require collaboration across IAM teams, HR source owners, and app owners.

| Issue | Typical owner needed |
|---|---|
| Wrong or missing HR attributes | Authoritative identity-source team |
| Attribute mapping, queues, connector logic | IAM or integration team |
| Target APIs, licenses, session-revocation support | App owner and target operations team |
| Approvals, permission conflicts, privilege exceptions | Permission owner or policy approver |
| Signs of unauthorized access during outage | Security incident response team |

Team names vary across organizations, yet every blocked job needs an accountable resolver and clear escalation path.

### Metrics to track

Overall job success rates can hide a handful of critical failing revocation jobs. Break down by action, application, and risk tier:

- Latency from effective date until grant or revocation verification.
- Age of oldest incomplete revocation request.
- Jobs in unknown state or needing manual action.
- Error rates by connector and root-cause class.
- Discrepancies detected via reconciliation.
- Cases of permissions re-granted by stale events or jobs.
- Retry volume and target rate-limit utilization.

Alert thresholds must tie to privilege sensitivity, business needs, and recovery capacity. Never treat one generic timeframe across all apps as universally adequate.

### Closing incidents based on postconditions

Close an incident only after confirming:

1. Current intent remains valid and confirmed by authoritative source.
2. Source identity to target account link is accurate.
3. In-scope changes applied and read back.
4. Access paths needing control are handled, or remaining gaps have explicit owners and policy-approved risk acceptance.
5. Stale jobs, pending retries, and manual changes are reconciled to prevent re-provisioning.
6. Evidence along with root cause and remediation actions are recorded.

If unaccepted risk persists or postconditions fail, never mark a revocation request complete merely because an email was sent to the app owner.

## 13. Mistakes to avoid

**Recreating immediately on timeout:** risks duplicates or double grants. Handle unknown outcomes and verify identity links.

**Using email as sole correlation key:** risks hitting the wrong account upon renames or address reuse. Use stable identifiers and trustworthy linking.

**Retrying all errors at the same cadence:** overloads targets without fixing data or approval errors. Classify and bound retries.

**Treating "command sent" as complete:** ignores async execution and partial failures. Verify postconditions at observable system layers.

**Deleting accounts to restart quickly:** risks data loss and exceeding ownership. Know pre-existing accounts and compensation impacts.

**Restoring revoked permissions when another step fails:** escalates privilege during deprovisioning failures. Continue reducing access toward current desired state.

**Locking only SSO and concluding all access is gone:** misses sessions, tokens, and local logins. Examine real access paths.

**Leaving manual fixes outside reconciliation:** next sync may restore wrong state. Reflect decisions in authoritative sources or governed exceptions.

**Replaying dead-letter queues without version checks:** can grant access from expired decisions. Recompute against current lifecycle before writing.

Handling provisioning failure effectively requires knowing what happened, what remains uncertain, and which state is currently permitted. Every recovery action must narrow that gap through controlled, verifiable steps aligned with least privilege.
