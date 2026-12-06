# Describing Actions, Required Permissions, and Impact Bounds

During an incident, a runbook might instruct “restart payment worker”, “disable feature flag”, “scale up replicas”, “drain node”, or “fail over database”. However, a short verb is not enough for a responder to execute safely. Which workload should be restarted, in which namespace/region, what permissions are required, who approves, how many requests are disrupted, how long does the operation take, what conditions require stopping, and how is the state verified afterward?

An operational action lacking impact bounds can turn a localized incident into a system-wide outage. A `kubectl delete pods` command without a clear selector can delete the wrong workload; a replay command without idempotency can create duplicate side effects; a failover without checking replication lag can cause data loss; an emergency permission without expiry can become permanent administrative privilege.

A good runbook must describe actions so that an authorized person can understand, check, execute, and verify them. Every action needs to answer six questions:

1. **When** is it permitted to execute?
2. **Who** is permitted to execute and what approval is required?
3. **Where and how far** does the impact reach?
4. **How** is it executed, with what preconditions and guardrails?
5. **When** must it stop or roll back?
6. **What evidence** confirms the result?

The overarching principle is that **permissions must be scoped appropriately to the action, scope must be as small as possible, and impact must have measurable bounds**. In emergencies, processes may be streamlined per policy, but identity, accountability, audit, and safety boundaries must not be lost.

This lesson belongs to the **Runbooks and playbooks** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact tiering, and organizing Incident Command to investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvement, and response drills.

**After this lesson, you can:**

- Write an action card with triggers, preconditions, expected effects, and verification.
- Describe permissions, identity, role, scope, and approvals.
- Design blast radius bounds by service, region, tenant, percentage, and time.
- Distinguish read-only, reversible, disruptive, and destructive actions.
- Apply dry-run, idempotency, concurrency/rate limits, and safety gates.
- Define stop conditions, rollback, and escalation.
- Record audit trails and verify results after operations.

## 1. A runbook action must be an operational contract

“Restart service” is an idea. An operational action needs clearly defined conditions, permissions, scope, and results.

| Component | Question | Example |
|---|---|---|
| **Trigger** | What allows considering the action? | Worker lag exceeds threshold for 10 minutes. |
| **Preconditions** | What must be true before running? | Queue is bounded; in-flight jobs have retry-safe semantics. |
| **Actor** | Who executes? | Payment on-call with the `payment-operator` role. |
| **Permission** | What permission is required? | Restart workloads in namespace `payment-prod`, without cluster-admin rights. |
| **Approval** | Who approves? | Service owner/IC per severity and policy. |
| **Scope** | Which target is affected? | One worker deployment in region A. |
| **Impact bound** | Maximum permitted impact? | At most one replica at a time; maintain at least N healthy replicas. |
| **Execution** | What are the execution steps? | Inspect → dry-run → restart one replica → observe. |
| **Stop/rollback** | When to stop? | Error rate rises or healthy replicas fall below floor. |
| **Verification** | How to know it succeeded? | Queue age drops, jobs complete, no duplicate effects. |
| **Audit** | What to record? | Actor, approval, target, timestamp, result, evidence. |

### 1.1. Write with specific verbs and targets

Do not write:

> Restart payment.

Write:

> Restart at most one replica of the `payment-worker` deployment in the production namespace of region A, after confirming at least two healthy replicas remain and no migration/maintenance is running. Keep current concurrency; observe queue age, job completion, and payment error rate for 5 minutes before considering the next replica.

Service names, namespaces, and counts in examples must be replaced with verified values from the real environment.

### 1.2. One action, one primary outcome

Do not bundle “restart worker, scale database, disable retries, and replay queue” into a single action. Split into steps with separate decision points and verifications. One step may alter the safety conditions for the next.

### 1.3. Distinguish action from rationale

- **Rationale:** why the operation is needed.
- **Action:** what will be changed.
- **Guardrail:** limits that must not be crossed.
- **Verification:** what proves the outcome.

Responders need to see all four, not infer guardrails from an explanatory paragraph.

## 2. Describing triggers and preconditions

An action should not be executed merely because an alert fired. Triggers indicate when an action may be considered; preconditions indicate whether the current environment is safe to execute it.

### 2.1. Triggers must tie to a failure mode

Examples:

- Queue oldest age exceeds business deadline.
- Circuit breaker remains open and dependency health has been confirmed.
- One region loses serving capability while backup region has sufficient capacity.
- Error rate increases after deployment and canary evidence indicates regression.
- Credential is about to expire and rotation window is confirmed.

Do not use “service unhealthy” without specifying signal, scope, and duration.

### 2.2. Preconditions are mandatory checks

Example before restarting a worker:

- Correct cluster, namespace, and deployment confirmed.
- Actor is using an individual/dedicated identity.
- Sufficient healthy capacity to tolerate losing one replica.
- In-flight jobs have safe retry/recovery mechanisms.
- No conflicting data migration or maintenance.
- Queue depth/oldest age recorded.
- Rollback/stop permissions and contact available if verification fails.

### 2.3. Distinguish required and recommended checks

| Type | Meaning | If not met |
|---|---|---|
| **Required precondition** | Mandatory safety condition. | Do not execute; escalate. |
| **Recommended check** | Increases confidence or lowers risk. | Record why skipped and who accepts. |
| **Informational** | Context helping the operator understand. | Does not block the action. |

Do not put a safety invariant in the “recommended” section.

### 2.4. Preconditions can expire

A dashboard snapshot from 20 minutes ago may no longer reflect current capacity. For rapidly changing conditions, verify right before the operation:

- Healthy replica count.
- Current leader/primary.
- Replication lag.
- Queue depth.
- Active deployments/maintenance.
- Current feature flag value.
- Current incident owner/approval.

### 2.5. If a precondition cannot be checked

Record unknown and halt the action if that condition protects data integrity, safety, or blast radius. Do not treat missing telemetry as pass.

## 3. Describing expected effects and side effects

The executor needs to know what state the action will change and what unintended effects could occur.

### 3.1. Expected effect

Write as observable outcomes:

- Restart one replica without losing full worker capacity.
- Disable a feature for the specified cohort.
- Reduce concurrency to the approved level.
- Drain a queue partition at a bounded rate.
- Shift partial traffic to the backup region.
- Rotate a credential and confirm new consumers authenticate successfully.

### 3.2. Side effects to disclose

- Connection resets or in-flight request failures.
- Temporary queue backlog growth.
- Cache cold-start and latency spikes.
- Retry/replay may create duplicates if semantics are not idempotent.
- Failover may increase replication lag or split-brain risk.
- Disabling a feature may impact revenue/user journeys.
- Credential rotation may cause old consumers to lose access.

### 3.3. Distinguish expected side effect from stop condition

A transient latency increase may fall within acceptable bounds; error budget burn or data mismatch may be an immediate stop condition. The runbook must state thresholds/decisions, not just list “there may be side effects”.

### 3.4. Expected effect is not a promise

An action to “scale up replicas” does not guarantee the queue will drain if the bottleneck is provider quota or the database. Clearly state the direct outcome of the action and the dependencies to monitor.

## 4. Classifying action risk levels

A simple taxonomy helps choose appropriate permissions and approvals. Organizations must adapt it to their risk policy.

| Class | Description | Example | Suggested governance |
|---|---|---|---|
| **A — Read-only** | Does not modify system state. | View metrics, describe resources, query read replica. | Scoped read role; audit logged as needed. |
| **B — Reversible low-impact** | Small change with fast rollback. | Restart one replica, adjust small canary percentage. | On-call role, preconditions, bounded scope. |
| **C — Disruptive** | Can affect user traffic/data processing. | Failover, disable core feature, drain queue, scale down. | Policy approval, IC/service owner, staged execution. |
| **D — Destructive/high-consequence** | Can lose data, cause irreversible changes, or create large blast radius. | Delete persistent data, force promote lagging replica, mass replay. | Specialized procedure, dual control, explicit authorization, backup/restore proof. |

### 4.1. Do not assign class by command name alone

`restart` may be Class B for one stateless replica, but Class C if restarting the entire payment fleet during peak. `scale` can safely add capacity, whereas scaling down a database primary can cause an outage.

### 4.2. Risk class by consequence and reversibility

Assess:

- Data loss/corruption potential.
- User/customer impact.
- Blast radius.
- Reversibility.
- Detection/verification quality.
- Time pressure.
- Dependency/common-cause risks.
- Regulatory/security obligations.

### 4.3. When class is unclear

Choose the more conservative class until the service owner/risk owner confirms. Do not downgrade a class to reduce approval burden.

## 5. Permissions: defining who can do what

Runbooks must state specific permissions instead of “requires admin access”.

### 5.1. Least privilege model

Permissions should be bounded by:

- **Identity:** specific human or workload identity.
- **Action:** get/list/patch/restart/scale/failover/replay.
- **Resource:** deployment, queue, database, feature flag.
- **Namespace/project/account:** environment and ownership boundary.
- **Region/cluster:** failure domain.
- **Time:** permission duration.
- **Condition:** incident ID, approved ticket, MFA, device/session posture.

### 5.2. Role-based access control (RBAC)

Roles group permissions by responsibility:

| Illustrative role | Permitted | Not permitted by default |
|---|---|---|
| `incident-observer` | View authorized dashboards/logs. | Modifying production. |
| `service-operator` | Restart/scale resources within service scope. | Cluster-wide admin or deleting persistent data. |
| `queue-operator` | Pause/resume queues, inspect backlogs. | Unbounded mass purge/replay. |
| `database-operator` | Read health/replication, run failover per policy. | Force promote without checking data loss risk. |
| `incident-commander` | Coordinate and approve per delegated authority. | Automatically holding all technical permissions. |

Role names are examples only. Map them to your real identity provider, cloud IAM, Kubernetes RBAC, and internal policies.

### 5.3. Attribute-based access control (ABAC)

ABAC can add conditions:

- Valid Incident ID.
- Qualifying severity.
- Actor belongs to on-call rotation.
- Target resource has matching label/service ownership.
- Permission valid only for a time window.
- Action on an allowlist.

### 5.4. Workload identity differs from human identity

Automation should use dedicated workload/service identities with narrow scope and credential rotation. Do not embed personal tokens in scripts or share credentials across responders.

### 5.5. Do not share accounts

Every operation must trace back to a real actor. Shared admin accounts destroy accountability and hinder investigation. Use individual identities, delegated roles, or audited break-glass.

## 6. Approval and separation of duties

Permission to execute and authority to approve are two different questions. A person with permission to run a command does not necessarily have authority to accept the risk of that action.

### 6.1. Approval matrix

| Action class | Executor | Suggested approval | Pre-execution evidence |
|---|---|---|---|
| A — Read-only | Responder with appropriate access | Usually no separate approval | Scope and data access. |
| B — Reversible low-impact | On-call/service operator | Per runbook or delegated authority | Preconditions, target, rollback. |
| C — Disruptive | Operator with specialized role | IC + service owner/incident policy | Impact assessment, capacity, stop criteria. |
| D — Destructive/high-consequence | Designated operator | Dual approval/explicit risk authority per policy | Backup/restore proof, exact target, peer verification. |

This is a reference framework. Incident severity, regulatory obligations, and risk policies may require different approvals.

### 6.2. Separation of duties

For high-consequence operations, separate responsibilities:

- Proposer of the action.
- Verifier of target/preconditions.
- Approver.
- Executor.
- Outcome verifier.

One person may combine multiple roles for low-risk actions. For destructive actions, there should be independent second-person verification.

### 6.3. Approval must bind to scope

An approval saying “failover approved” is insufficient. Record:

- Specific primary/target.
- Region/cluster/database.
- Replication lag conditions.
- Data loss tolerance.
- Expected user impact.
- Stop/abort conditions.
- Decision owner.

If the target or scope changes, the old approval may no longer be valid.

### 6.4. Emergency approvals

In major incidents, delegated authority or emergency approval may be used per policy. Record:

- Why standard process could not be followed.
- Who decided and basis of authority.
- Action/scope/duration.
- Who was notified.
- Post-action review.

Do not turn “we are in an incident” into free rein to execute any operation.

## 7. Just-in-time access and break-glass

Standing administrative privileges increase blast radius if credentials are leaked or mistakes occur. JIT grants permissions for the needed time and scope; break-glass is for emergencies when normal access does not suffice.

### 7.1. JIT access

A JIT request should record:

- Incident/ticket reference.
- Actor and current role.
- Specific permission/resource.
- Reason and intended action.
- Approver.
- Start/end time.
- MFA/strong authentication.
- Audit destination.
- Revocation/expiry behavior.

### 7.2. Permission duration

Permissions should auto-expire in the shortest time needed for the task. If extension is required:

- State the reason.
- Verify the incident is still active.
- Verify target/scope are still valid.
- Approver re-confirms.
- Record the new timestamp.

Do not let JIT roles become permanent memberships due to forgotten revocation.

### 7.3. Break-glass controls

- Use only when policy conditions are met.
- Individual identity, MFA, and strong audit.
- Minimum scope/permissions for the task.
- Alert when privilege is activated.
- Record command/action history.
- Automatic expiry/revocation where feasible.
- Mandatory post-use review.

### 7.4. Break-glass does not bypass safety invariants

If an operation risks data loss, destructive scope, or broad impact, corresponding guardrails and authority still apply. Emergency access does not turn a dangerous operation into a safe one.

### 7.5. Unavailable credentials

If the actor cannot authenticate or there is no audit trail, halt privileged operations unless a policy-approved and logged emergency mechanism exists. Do not share passwords/tokens over chat to save time.

## 8. Bounding blast radius across multiple dimensions

Blast radius is the scope of impact when an action fails or has side effects. A good bound must be concrete and verifiable.

### 8.1. Bounding dimensions

| Dimension | Example bound |
|---|---|
| **Service** | Only `payment-worker`, do not touch `checkout-api`. |
| **Environment** | Only production region A, do not apply to staging/other regions. |
| **Region/zone** | One zone or one region at a time. |
| **Tenant/customer cohort** | Allowlisted tenant/test cohort only. |
| **Traffic percentage** | Canary max 5% before checkpoint. |
| **Resource count** | One replica/node/partition at a time. |
| **Data range** | Only records in defined time range and status. |
| **Time** | 10-minute action window; must stop/review at expiry. |
| **Concurrency/rate** | Max N workers or R operations/s. |
| **Cost/quota** | Do not exceed approved budget/quota. |

### 8.2. Scope must have an allowlist

Prefer a verified target allowlist. If using selectors/labels, check:

- Does the selector match the exact resources?
- Could a new resource accidentally carry the same label?
- Are namespace/account/region correct?
- Is the actual count within bounds?
- Are out-of-scope targets included?

### 8.3. Exact targets before wildcards

Broad selectors like all namespaces, all tenants, or all partitions require special approval/guards. Runbooks should start from exact targets, then expand step by step based on evidence.

### 8.4. Bounds must have explicit numbers or conditions

Do not write:

> Impact only a small portion.

Write:

> Start with at most one replica in region A; do not proceed if healthy replica count drops below the approved floor or checkout SLI drops past the stop threshold.

### 8.5. Scope expansion is a new decision

After each stage:

- Collect verification evidence.
- Compare impact against guardrails.
- IC/owner decides to continue, hold, or roll back.
- Record target and approval for the next stage.

Do not auto-expand merely because the previous step did not throw an error.

## 9. Time bounds and expiry for actions

An action without time bounds can leave the system in a degraded state indefinitely.

### 9.1. Types of time bounds

- **Execution timeout:** maximum time a command is allowed to run.
- **Observation window:** how long to observe before deciding next steps.
- **Action expiry:** when temporary permissions or changes expire.
- **Review checkpoint:** when the owner must re-evaluate.
- **Recovery deadline:** business/system deadline to preserve.

### 9.2. Example

> Reduce worker concurrency to 20 for at most 30 minutes. Observe goodput, oldest queue age, and provider quota every 5 minutes. If queue age continues rising for two consecutive checkpoints or checkout SLI crosses the stop threshold, stop expanding and escalate. After 30 minutes, the service owner must extend with approval or restore the previous value.

Illustrative numbers must be calibrated to real capacity and SLOs.

### 9.3. Do not leave temporary state unowned

Every temporary change requires:

- Operational owner.
- Previous value.
- New value.
- Expiry/review time.
- Restore conditions.
- Alert if expiry is missed.

## 10. Rate limits, concurrency limits, and execution budgets

Automated or repeated actions can amplify an incident without a budget.

### 10.1. Rate limit

Limits the number of operations per unit of time:

- API calls/s.
- Queue messages/minute.
- Replay records/minute.
- Tenant actions/hour.

### 10.2. Concurrency limit

Limits simultaneous operations:

- One node drain at a time.
- One database failover operation.
- Maximum N reconciliation workers.
- One region canary before expansion.

### 10.3. Execution budget

Record:

- Max attempts.
- Max duration.
- Max records/objects.
- Max concurrency.
- Max rate.
- Max cost/quota.

### 10.4. Backpressure and queueing

If an action creates extra work, you must know where work is buffered, queue limits, and behavior when full. Do not shift overload from one service to another without bounds.

### 10.5. Rate limits do not replace idempotency

A slow replay action can still create duplicate effects if re-run after a timeout. Idempotency keys, checkpoints, and deduplication semantics are needed.

## 11. Dry-run and preview

Dry-run allows checking targets and expected changes before execution. It is helpful, but does not prove the real operation will be safe.

### 11.1. Dry-run must show

- Selected targets/resources.
- Object counts.
- Scope/region/tenant.
- Expected changes.
- Preconditions pass/fail.
- Recognized permissions/approvals.
- Warnings/side effects.
- Excluded targets.

### 11.2. Comparing preview with actual

After running, record:

- Preview timestamp.
- Actual execution timestamp.
- Expected vs. actual target count.
- Changed config/version.
- Objects that failed to apply.
- Side effects.

If actual scope differs from preview, stop and investigate.

### 11.3. Dry-run does not guarantee zero side effects

Some systems only simulate validation, not concurrency, races, quotas, or dependency behavior. Runbooks must state the limitations of dry-run.

### 11.4. Do not use dry-run as approval

A passing preview does not replace an authorized approver for Class C/D actions.

## 12. Idempotency and safe retry for runbook actions

Responders may not know whether a command completed if a terminal times out or a session disconnects. Re-running a non-idempotent action can double side effects.

### 12.1. Idempotent actions

An idempotent action can be run multiple times with the same input without altering outcomes unexpectedly. For example, setting a feature flag to a specific value can be idempotent if target/version are specified; “increment concurrency by 10” is not idempotent if repeated.

### 12.2. Recording execution ID/checkpoint

For replay/migration/reconciliation operations:

- Unique execution ID.
- Stable item/operation key.
- Checkpoint/offset.
- Deduplication.
- Retry policy.
- Partial completion state.
- Resume/abort procedure.

### 12.3. When uncertain whether a command ran

Do not re-run immediately. First:

1. Check actual state.
2. Look up audit/execution ID.
3. Reconcile side effects.
4. Determine whether the action is idempotent.
5. Retry only per approved procedure.

### 12.4. Do not treat command exit code as outcome

A command can return a timeout while the change actually applied. Conversely, exit code 0 may only confirm request accepted, not that the service is healthy.

## 13. Preconditions for data and database operations

Data operations can be irreversible. Permissions and impact boundaries must be stricter than for stateless operations.

### 13.1. Before failover/promote

- Identify primary and candidate.
- Check replication lag and last durable commit.
- Confirm quorum/leader state.
- Assess split-brain risk.
- Define RPO/data-loss tolerance.
- Check client routing and fencing.
- Obtain owner/approval per policy.
- Have a recovery/failback plan.

### 13.2. Before replay/reprocess

- Define source range/partition.
- Confirm idempotency/deduplication.
- Estimate rate, concurrency, and downstream capacity.
- Check for poison messages/invalid records.
- Define DLQ/quarantine.
- Have stop conditions and checkpoints.
- Record expected side effects.

### 13.3. Before data correction

- Have exact query/target range.
- Preview row count.
- Verified backup/snapshot or recovery path.
- Peer review of query.
- Clear transaction boundary.
- Before/after audit.
- Data owner approval.

### 13.4. Do not put generic destructive commands in runbooks

Do not provide an unfiltered DELETE/UPDATE command, one without a preview, or one without transaction/recovery guards. If a destructive operation is necessary, use a specialized procedure, target allowlist, second-person verification, and an exact change record.

## 14. Stop conditions and abort criteria

Stop conditions must be written before the action begins. During an incident, responders should not have to invent stop thresholds after side effects have already occurred.

### 14.1. Categories of stop conditions

- **Safety:** data integrity/security invariant threatened.
- **Scope:** actual target exceeds allowlist or blast-radius bound.
- **Capacity:** healthy replicas/headroom drop below floor.
- **User impact:** SLI/error budget exceeds threshold.
- **Dependency:** provider/quota/replication state no longer meets preconditions.
- **Observability:** lost telemetry makes impact indeterminable.
- **Time:** action/execution window expires.
- **Authority:** approval expires or incident owner changes.

### 14.2. Stop must be a clear action

Do not just write “stop if things get worse”. State:

1. Which signal triggers a stop.
2. Who has authority to order a stop.
3. Which command/measure halts further changes.
4. What state the system is held in.
5. Who must be notified.
6. What conditions allow resuming.

### 14.3. Stop does not always mean rollback

If rollback risks losing data or causing larger side effects, stop expansion first, hold a safe state, and escalate. Runbooks must distinguish:

- Stop new executions.
- Pause/disable automation.
- Roll back config/code.
- Restore prior traffic routing.
- Resume only after approval.

### 14.4. Do not override stop conditions under pressure

If a stop condition is hit, proceed only when an authorized decision owner evaluates evidence, risk, and alternatives. Clearly record the decision and rationale.

## 15. Rollback and recovery paths

Rollback must be described before executing an action, even if the action appears reversible.

### 15.1. Rollback plan

- State/config before the change.
- Exact restoration method.
- Who has authority to restore.
- Rollback conditions.
- Remaining side effects.
- Data migration/compatibility constraints.
- Verification after rollback.
- Escalation if rollback fails.

### 15.2. Reversible does not mean consequence-free

Toggling off a feature flag can be reversed quickly, but users who already started a journey may be left in an intermediate state. Restarting a service may restore processes without automatically recovering in-flight work. Record residual effects as well.

### 15.3. Roll-forward when rollback is unsafe

If a schema migration is incompatible or data has changed, rolling back code may corrupt state. The runbook must indicate:

- When rollback is prohibited.
- Approved forward-fix.
- Data repair/reconciliation owner.
- Stopping further rollout.
- Restore/backup decision path.

### 15.4. Verification after rollback

Do not just confirm config reverted to the old value. Check user journeys, dependencies, data state, backlog, telemetry, and side effects.

## 16. Post-action verification

Every action must have its own expected result and verification. If it cannot be verified, the state is unknown/monitoring—do not automatically mark it successful.

### 16.1. Verification by action type

| Action | Verification |
|---|---|
| Restart workload | Replica count, readiness, error rate, in-flight work, queue age. |
| Scale out | Healthy capacity, scheduling, goodput, dependency saturation. |
| Disable feature | Flag value/scope, core journey, downstream load, user impact. |
| Drain node | Workload rescheduled, PDB/availability, node empty, no stuck pods. |
| Replay queue | Processed count, duplicate effects, DLQ, checkpoint, downstream rate. |
| Failover | Leader/fencing, replication state, read/write path, data consistency, user journey. |
| Rotate credential | New consumers authenticate, old credential revoked, no hidden stale clients. |

### 16.2. Before and after checks

Record pre-action baseline and post-action snapshot:

- Timestamp.
- Scope/target.
- Config/version.
- Metric values.
- Expected vs. actual.
- Side effects.
- Remaining work.

### 16.3. Verification must follow logical outcomes

Payment example:

- Do not check only HTTP 200.
- Check final payment state.
- Reconcile provider/internal ledger.
- Check for duplicate/missing effects.
- Identify remaining pending/unknown items.

### 16.4. Who verifies?

Class A/B actions may be verified by the operator per policy. Class C/D should have an appropriate verifier/service owner or data/security owner. The executor should not be the sole verifier that a destructive operation is safe.

## 17. Audit trail and evidence

The audit trail must be sufficient to reconstruct who did what, when, on which target, under what authority, and with what outcome.

### 17.1. Audit fields

- Incident ID/change/ticket.
- Action ID and runbook version.
- Actor identity/workload identity.
- Approver and approval timestamp.
- Role/permission/JIT grant reference.
- Target/scope/selector.
- Preconditions result.
- Dry-run/preview output.
- Command/API request reference.
- Start/end time and execution ID.
- Result/exit status.
- Before/after state.
- Stop/rollback decisions.
- Evidence links.

### 17.2. Do not store secrets in audit logs

Record credential references/identity metadata, not passwords, tokens, private keys, or raw sensitive payloads. Logs must have access control and retention per policy.

### 17.3. Audit must resist tampering

For high-consequence actions, use an independent or append-only audit source per platform capabilities. The action executor should not have permission to delete related history.

### 17.4. Record aborted actions too

Aborted attempts are also important evidence:

- Which preconditions failed?
- Which targets were previewed?
- Who stopped and why?
- Were there partial side effects?
- What follow-up is needed?

## 18. Describing actions for automation and self-service tools

Automation can act faster than humans, but speed amplifies blast radius if guardrails are missing.

### 18.1. Automation contract

Every automation needs:

- Input schema and validation.
- Actor/workload identity.
- Allowed targets.
- Permission scope.
- Approval/confirmation rule.
- Dry-run/preview.
- Idempotency/execution ID.
- Rate/concurrency/time limits.
- Stop/kill switch.
- Audit output.
- Post-action verification.

### 18.2. Safe defaults

- Default to read-only/preview where possible.
- Target must be explicitly selected.
- Do not default to all regions/all tenants.
- Enforce max count/rate/concurrency.
- Reject if preconditions are missing or telemetry is stale.
- Reject if approval is no longer valid.
- Do not blindly retry destructive operations.

### 18.3. Interactive confirmation

Before Class C/D actions, display:

- Environment/account/region.
- Exact targets and count.
- Expected change.
- Impact bound.
- Approval reference.
- Stop/rollback summary.

Confirmation must bind to the previewed payload/scope. If the payload changes, re-preview and re-approve.

### 18.4. Kill switch

Automation must be stoppable independently from the system it controls. Check:

- Who has permission to trigger it?
- Can running queues/workers be stopped?
- How is partial execution recorded?
- Can it resume safely?
- Does the kill switch depend on the same failing control plane?

## 19. Action patterns for common operations

### 19.1. Restart one replica

**Purpose:** recover a stuck process while the service retains enough capacity.

**Preconditions:** verify workload is stateless or in-flight work has recovery; healthy replicas above floor; right namespace/region; no migrations.

**Permission:** service operator with patch/restart permission scoped to the deployment.

**Impact bound:** one replica at a time; do not restart the entire deployment.

**Stop:** readiness drops below floor, error rate increases, queue age continuously grows.

**Verification:** replica ready, traffic distributed, queue/job completion normal.

### 19.2. Scale out workers

**Purpose:** increase processing capacity when downstream still has headroom.

**Preconditions:** sufficient provider/database quota; worker not CPU-independent bottlenecked; queue partitioning allows parallelism.

**Permission:** scale within service namespace and approved min/max bounds.

**Impact bound:** increase in stages; cap max replicas and concurrency.

**Stop:** downstream saturation, throttling, error rate, or cost exceeds guard.

**Verification:** goodput rises, oldest age drops, downstream stays within SLO.

### 19.3. Disable feature flag

**Purpose:** reduce load or prevent an impactful code path.

**Preconditions:** confirm exact flag, owner, cohort, and fallback behavior.

**Permission:** feature-flag operator; approval per business criticality.

**Impact bound:** start with a small cohort or specific region; record expiry.

**Stop:** core journey degrades or fallback causes data inconsistency.

**Verification:** flag value/scope, user journey, downstream load, and residual state.

### 19.4. Pause queue consumer

**Purpose:** prevent further processing when downstream is unsafe.

**Preconditions:** queue durable, sufficient backlog capacity, producer behavior understood.

**Permission:** queue operator on the specific queue/consumer.

**Impact bound:** one consumer group/partition; do not pause the entire event platform.

**Stop/review:** approaching backlog/retention deadline; consumer pause has expiry.

**Verification:** consumption rate drops to 0 in intended scope, backlog grows within bounds, producers monitored.

### 19.5. Replay messages

**Purpose:** reprocess missed/failed messages after the cause is resolved.

**Preconditions:** source range, checkpoint, idempotency, poison message handling, downstream capacity.

**Permission:** replay operator; service/data owner approval per risk.

**Impact bound:** small batches, rate/concurrency limits, partition allowlist.

**Stop:** duplicate effects, DLQ rises, latency/queue age exceeds guard.

**Verification:** processed count, final state, duplicates, checkpoint, and reconciliation.

### 19.6. Failover region/database

**Purpose:** shift serving/primary role when current failure domain cannot serve.

**Preconditions:** candidate health, replication lag, quorum/fencing, capacity, data-loss tolerance, routing readiness.

**Permission:** specialized operator role and explicit approval.

**Impact bound:** exact service/database/region; do not promote multiple candidates simultaneously.

**Stop:** split-brain signal, unknown replication state, fencing failure, or data-loss risk exceeding authority.

**Verification:** single writer, read/write paths, consistency, user journey, replication recovery.

### 19.7. Rotate credential

**Purpose:** replace an expiring or suspected compromised credential.

**Preconditions:** consumer inventory, overlap window, secret distribution, rollback/revoke plan.

**Permission:** secret manager role scoped to the secret path; no broad admin needed.

**Impact bound:** one credential/service cohort at a time.

**Stop:** consumer authentication failures exceed guard or secret distribution is incomplete.

**Verification:** new credential works, old credential revoked per plan, no stale consumers.

### 19.8. Drain node

**Purpose:** move workloads off a node before maintenance or when a node shows errors.

**Preconditions:** workload distribution, PodDisruptionBudget, spare capacity, stateful volumes, and topology constraints checked.

**Permission:** cluster operator with permission to drain the specific node, without cluster-admin if policy allows narrow scope.

**Impact bound:** one node at a time; do not simultaneously drain nodes in the same failure domain.

**Stop:** eviction blocked, healthy capacity below floor, stateful workload cannot detach/reattach safely.

**Verification:** workload rescheduled, readiness met, volumes attached properly, no unexpected disruption.

### 19.9. Modify runtime configuration

**Purpose:** adjust timeout, concurrency, rate, or feature behavior.

**Preconditions:** confirm source of truth, config version, allowed range, precedence, and propagation time.

**Permission:** config operator only for approved service/keys.

**Impact bound:** one key/cohort/region at a time; values within policy min/max.

**Stop:** inconsistent config propagation, metrics worsen, or service fails to read config.

**Verification:** effective config at runtime, behavior, and rollback value.

### 19.10. Purge/delete data

**Purpose:** used only when an approved specialized data cleanup procedure exists.

**Preconditions:** exact dataset/range, retention/legal hold, backup/restore, preview row count, peer-reviewed query, and data owner approval.

**Permission:** narrowly scoped data operator; time-bound destructive permission.

**Impact bound:** batch/range allowlist; row count cap; transaction/rollback if platform supports.

**Stop:** row count exceeds preview, wrong target, lock/replication lag exceeds guard, or audit mismatch.

**Verification:** before/after counts, integrity constraints, downstream consistency, and audit.

Do not place a generic purge command in routine response runbooks. Separate it into a procedure with a change record and dual control.

## 20. Action card template for runbooks

An action card should stand alone enough for a responder to execute without guessing across multiple pages.

~~~yaml
action_id: ACT-PAY-RESTART-01
title: 'Restart at most one payment worker replica'
purpose:
  failure_mode: 'Worker process stuck, not processing jobs despite healthy dependency'
  expected_effect: 'Recover one worker process without losing full capacity'
classification:
  risk_class: B
  reversible: true
trigger:
  signals:
    - 'Worker heartbeat stale above approved threshold'
    - 'Queue oldest age rising while downstream is healthy'
preconditions:
  required:
    - 'Correct cluster, namespace, region and deployment'
    - 'At least two other replicas healthy'
    - 'In-flight jobs have retry/idempotency semantics'
    - 'No conflicting migration or maintenance'
  recommended:
    - 'Record baseline queue age and completion rate'
permissions:
  actor_role: 'service-operator'
  resource_scope: 'payment-worker deployment, region A'
  actions:
    - 'read deployment/pod status'
    - 'restart one replica'
  approval:
    required: true
    approver: 'payment service owner or IC per policy'
    reference: 'incident ID'
impact_bounds:
  max_replicas_per_step: 1
  min_healthy_replicas: 2
  region_allowlist:
    - 'region-a'
  execution_timeout_seconds: 120
  observation_window_seconds: 300
stop_conditions:
  - 'Healthy replicas below floor'
  - 'Checkout error rate exceeds stop threshold'
  - 'Queue oldest age keeps rising across two checkpoints'
rollback:
  method: 'Stop further restarts; restore previous deployment/config if changed'
  owner: 'payment service owner'
verification:
  - 'Replica readiness and heartbeat return'
  - 'Job completion rate recovers'
  - 'No increase in duplicate payment effects'
audit:
  required:
    - 'actor'
    - 'approver'
    - 'incident_id'
    - 'target'
    - 'timestamp'
    - 'before_after_state'
    - 'evidence_link'
~~~

This is a descriptive template, not a ready-to-run automation config. Role names, targets, thresholds, and approvals must map to the real system.

### 20.1. Fields not to omit

- Exact target and environment.
- Required preconditions.
- Permission/action/resource scope.
- Approval rule.
- Impact bound.
- Stop condition.
- Verification.
- Audit.

### 20.2. Separate action cards from policy references

An action card can link to general policies on JIT, data handling, or severity. However, information that directly decides whether it may run must appear right inside the card, without forcing the responder to search during an emergency.

## 21. Safe inspection and preview command examples

The examples below illustrate separating inspection from mutation. Replace placeholders with verified targets; do not copy templates verbatim into production.

### 21.1. Kubernetes: inspect before changing

~~~bash
# Read-only: verify context and namespace
kubectl config current-context
kubectl get namespace payment-prod

# Read-only: inspect exact deployment and replica count
kubectl -n payment-prod get deployment payment-worker
kubectl -n payment-prod get pods -l app=payment-worker -o wide

# Read-only: check disruption budget and events
kubectl -n payment-prod get pdb
kubectl -n payment-prod get events --sort-by=.lastTimestamp
~~~

These commands are examples only. Context/namespace/label names must be confirmed and read permissions must be appropriate.

### 21.2. Kubernetes: preview manifest

~~~bash
# Preview diff before applying
kubectl diff -n payment-prod -f approved-worker-config.yaml

# Validate manifest client-side/server-side per cluster policy
kubectl apply --dry-run=server -n payment-prod -f approved-worker-config.yaml
~~~

Server-side dry-run checks part of the API validation; it does not simulate full scheduling, runtime behavior, or downstream impact.

### 21.3. Bounded execution

When a runbook allows restarting one specific pod, the target must come from a verified list and undergo a peer check. Do not use wildcards or broad selectors without knowing the number of matching objects. Execute one target, observe, and only then decide the next step.

### 21.4. Do not paste secrets into the command line

Command lines can appear in shell history, process lists, or audit logs. Use a secret manager/workload identity per policy; do not pass tokens/passwords as arguments or paste them into incident chat.

## 22. Guardrailed database operation examples

The examples below focus on control structure; they do not replace DBA procedures or data change reviews.

### 22.1. Preview row count

~~~sql
BEGIN TRANSACTION READ ONLY;

SELECT COUNT(*) AS candidate_rows
FROM payment_operations
WHERE state = 'unknown'
  AND created_at >= :approved_start_time
  AND created_at < :approved_end_time
  AND provider = :approved_provider;

ROLLBACK;
~~~

Queries must be peer-reviewed and bounded by exact range/provider. Bind parameters rather than concatenating strings from untrusted input.

### 22.2. Read-only before modifying

~~~sql
SELECT
    operation_id,
    state,
    provider_reference,
    updated_at
FROM payment_operations
WHERE operation_id = :approved_operation_id;
~~~

### 22.3. When correction is required

The procedure must define:

- Exact rows/keys.
- Before image.
- Expected after image.
- Transaction boundary.
- Concurrency/locking behavior.
- Rollback/recovery.
- Dual review.
- Audit.

Do not place generic production UPDATE/DELETE statements in playbooks without exact approved parameters and a specialized procedure.

## 23. Decision flow before executing an action

~~~mermaid
flowchart TD
    A["Action proposed"] --> B{"Trigger and preconditions pass?"}
    B -->|No| C["Do not execute; gather evidence or escalate"]
    B -->|Yes| D{"Risk class and authority known?"}
    D -->|No| C
    D -->|Yes| E["Preview exact target and impact bound"]
    E --> F{"Approval required and valid?"}
    F -->|No / expired| C
    F -->|Yes / not required| G["Execute one bounded step"]
    G --> H{"Stop condition reached?"}
    H -->|Yes| I["Stop / safe state / rollback decision"]
    H -->|No| J["Verify expected effect and side effects"]
    J --> K{"Evidence passes?"}
    K -->|No| I
    K -->|Yes| L["Record audit and next checkpoint"]
    L --> M{"Expand scope?"}
    M -->|Yes| D
    M -->|No| N["Complete action and hand off"]
~~~

### 23.1. Decisions that must not be skipped

- Trigger/preconditions fail → do not run.
- Permission/approval unclear → do not run.
- Preview exceeds scope → fix target and re-preview.
- Stop condition hit → stop and evaluate.
- Verification fails → do not expand scope.
- Scope expansion → new decision/approval.

### 23.2. Incident Commander does not replace resource owner

The IC coordinates and may hold delegated authority. However, service/data/security owners still need to participate when policy requires domain decisions or accepting risks within their domain.

## 24. Permission preflight and handling access failures

Permissions must be verified before the action starts, not midway through an operation.

### 24.1. Access preflight

- Actor logged in with individual identity.
- MFA/session requirements met.
- Current role/permission matches the action.
- Resource scope matches target.
- JIT grant still valid.
- Approval reference valid.
- Audit logging active.
- Escalation path available if permissions are missing.

### 24.2. Permission denied

When permission is denied:

1. Do not try another account or shared credentials.
2. Check whether actor, target, and action are in the right scope.
3. Verify JIT request/approval.
4. Call access owner/incident commander per escalation path.
5. If emergency access is needed, follow the break-glass policy.
6. Record the denial and next decision.

### 24.3. Do not broaden permissions to fix a scope error

If a role does not permit the target, first verify whether the target belongs to the right service/region. Do not request `cluster-admin` just because a scoped role cannot touch an out-of-scope resource.

### 24.4. Permissions revoked mid-action

Do not attempt to continue using another session/token. Check partial execution and actual state; record whether changes took effect. If continuation is needed, request a new grant with clear scope/approval.

## 25. Managing approval and execution state

An action can transition through multiple states:

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Preflight
    Preflight --> Rejected: Preconditions fail
    Preflight --> AwaitingApproval: Approval required
    Preflight --> Authorized: Approval not required
    AwaitingApproval --> Authorized: Valid approval
    AwaitingApproval --> Expired: Approval timeout
    Authorized --> Previewed
    Previewed --> Executing: Target and bounds verified
    Executing --> Stopped: Stop condition
    Executing --> Verifying: Execution finished
    Stopped --> Reviewing
    Verifying --> Completed: Evidence passes
    Verifying --> Reviewing: Evidence fails/unknown
    Reviewing --> Authorized: New decision
    Completed --> [*]
    Rejected --> [*]
    Expired --> [*]
~~~

### 25.1. Approval lifecycle

- Approval includes incident ID, action ID, and exact scope.
- Approval has an expiry.
- If scope/payload changes, re-preview and re-approve.
- Approver must hold corresponding authority.
- Execution must link to approval reference.
- Canceling an action must revoke unneeded grants.

### 25.2. Approval timeout

If the approver does not respond:

- Keep the action in `AwaitingApproval`.
- Escalate to the defined alternate approver.
- Do not interpret silence as consent.
- Choose another containment option within existing authority if needed.

### 25.3. Approval does not replace preconditions

An approver can accept an evaluated risk, but cannot turn an unidentified target or missing telemetry into a safe condition. Mandatory preconditions must still be checked.

## 26. Protecting scope in automation and shell

Common errors arise from broad inputs, unclear selectors, or scripts pulling targets from wrong variables.

### 26.1. Validate targets

- Reject empty targets.
- Reject wildcards without explicit approval.
- Allowlist environment/region/resource type.
- Check resolved target count.
- Check owner/service labels.
- Require exact confirmation when target count exceeds bounds.

### 26.2. Fail closed

If unable to determine:

- Current context.
- Environment.
- Resource owner.
- Target count.
- Approval state.
- Permission scope.

then automation must stop, never pick the broadest default.

### 26.3. Avoid shell injection and input confusion

- Do not concatenate chat/user input directly into shell commands.
- Validate identifiers against allowlist/format.
- Use argument arrays/structured APIs where possible.
- Do not evaluate command text from tickets.
- Quote/escape inputs for the specific shell.
- Log command metadata without logging secrets.

### 26.4. Check environment/context

For multi-cluster/account tools, print and verify context/account/region before every mutating action. Do not rely on an open terminal tab or context selected from a prior task.

## 27. Calculating impact bounds before running

Impact bounds should be based on capacity and user impact, not arbitrary numbers.

### 27.1. Capacity floor

If there are N healthy replicas and an action takes down at most k replicas, verify:

- Can remaining capacity handle expected load?
- Is there spare capacity in another failure domain?
- Are PodDisruptionBudget/quorum preserved?
- Can downstream absorb shifted traffic?

Do not assume replica count equals throughput; replicas may vary in capacity.

### 27.2. Traffic percentage

Canary percentages must consider:

- Actual request volume.
- Tenant/region distribution.
- Error budget.
- Sample size.
- Dependency quota.
- Blast radius if config is wrong.

5% of traffic on a large tenant may exceed 50% of traffic on a small tenant. Describe cohort and volume, not just percentage.

### 27.3. Data range

For replay/correction:

- Start/end timestamp and timezone.
- Partition/key range.
- State filter.
- Max records.
- Max runtime.
- Deduplication key.
- Expected downstream effects.

### 27.4. Impact estimates with uncertainty

Record ranges and assumptions. If unable to estimate, start with the smallest safe batch, measure actual impact, and only then decide to expand.

## 28. Action execution log

A minimal execution log:

~~~text
Incident ID:
Action ID / runbook version:
Risk class:
Actor identity:
Approver / approval reference:
JIT grant reference:
Target / scope:
Preconditions:
Preview result:
Start / end time:
Execution ID:
Expected effect:
Actual effect:
Stop conditions reached:
Rollback / recovery:
Verification evidence:
Residual impact:
Next owner / review:
~~~

### 28.1. Record unexpected results too

If an action completes but side effects differ from expected, document it clearly. Do not just write “success” based on exit code.

### 28.2. Evidence links

Link to:

- Audit event.
- Deployment/config diff.
- Dashboard/time range.
- Masked logs/traces.
- Approval record.
- Before/after snapshots.

### 28.3. Handoff

If a temporary action remains active, the incoming responder must know:

- Current state/value.
- Owner.
- Expiry.
- Rollback method.
- Side effects.
- Review checkpoint.

## 29. Case study: restart worker or scale out?

### 29.1. Situation

Payment worker queue oldest age is increasing. Some pods have stale heartbeats; provider latency is also increasing. Proposals are made to restart the entire deployment or double worker replicas.

**Hypothetical signals:**

| Signal | Value | Meaning |
|---|---:|---|
| Queue oldest age | 9 minutes | Exceeded 5-minute business target. |
| Healthy worker replicas | 3/6 | Capacity cut in half. |
| Provider latency p95 | 2.4 seconds | Dependency is slowing down. |
| Provider throttling | 18% | Increasing load could worsen the situation. |
| Payment unknown operations | 120 | Data outcomes must be protected. |

### 29.2. Two initial proposals

**A — Restart entire worker deployment:** may free stuck processes but temporarily eliminates all processing capacity and does not address provider throttling.

**B — Double worker scale:** may increase concurrency toward a throttling provider, worsening retry/backlog amplification.

### 29.3. Preflight and decision

| Check | Result |
|---|---|
| Does provider have headroom? | No; 18% throttling. |
| Can we restart all replicas? | No; healthy capacity is already low. |
| Are stuck replicas confirmed? | Yes, two replicas stale. |
| Is in-flight work retry-safe? | Only a confirmed subset. |
| Is there a safer action? | Pause scheduling for stale workers, restart one replica at a time within bounds. |

### 29.4. Selected action

- Risk class B/C per policy as it may disrupt processing.
- Actor: payment service operator.
- Approval: service owner/IC per incident policy.
- Scope: at most one stale replica at a time in region A.
- Preconditions: at least two healthy replicas remain; target's in-flight work drained/quarantined.
- Impact bound: do not increase concurrency; do not scale past provider budget.
- Stop: healthy replicas below floor, duplicate effects, provider throttling rises, or checkout SLI worsens.
- Verification: heartbeat/readiness, job completion, oldest age, provider throttling, and payment reconciliation.

### 29.5. Hypothetical outcome

After handling one replica at a time:

- Healthy workers recover to 5/6.
- Provider throttling drops while concurrency remains steady.
- Queue oldest age begins declining.
- The 120 unknown operations remain on the reconciliation path, without blind replay.

The action does not automatically end the incident. Queue drain and final payment outcomes must still be monitored.

### 29.6. Lessons

- Restarting and scaling are two distinct actions with different impacts.
- Adding capacity does not help when the bottleneck is dependency quota.
- Per-replica scoping reduces blast radius.
- Unknown data states must be protected throughout operations.
- Approval does not replace preconditions and post-action verification.

## 30. Common mistakes when describing actions and permissions

| Mistake | Consequence | Better practice |
|---|---|---|
| **“Needs admin access.”** | Overbroad privilege, target unclear. | Specify action/resource/scope/time. |
| **Actor omitted.** | Unclear who is accountable. | Specific individual identity and role. |
| **Approval unbound to scope.** | Executing beyond what was approved. | Bind approval to exact target/payload. |
| **Restart all.** | Large blast radius. | One target per step, verify then expand. |
| **Wildcard selector.** | Selecting wrong resources. | Allowlist, preview count, peer-check. |
| **No expiry.** | Temporary change/permission lingers. | Expiry, owner, and review alert. |
| **Dry-run treated as absolute safety.** | Misses runtime/race/quota issues. | State dry-run limitations and canary. |
| **Retrying command on timeout.** | Duplicate side effects. | Check state/execution ID before retry. |
| **Exit code 0 means success.** | Business outcome unchecked. | Post-action verification. |
| **Rollback missing from card.** | Unclear how to recover. | Write rollback/forward-fix upfront. |
| **IC holds all permissions.** | Confusing coordination with technical authority. | Delegated authority and resource-owner approval. |
| **Break-glass unaudited.** | Unable to trace actor/action. | Individual identity, MFA, logging, review. |
| **Scaling to fix every backlog.** | May overload downstream. | Check bottleneck/quota first. |
| **Non-idempotent replay.** | Duplicate processing. | Stable key, checkpoint, rate bound. |
| **Not logging aborted actions.** | Lost evidence of safety gates. | Record denials/stops and partial effects. |

## 31. Measuring action/runbook quality

Do not measure a runbook by page count or step count. Measure its ability to help an authorized person execute accurately, within defined scope, and verify the result.

| Indicator | Question | How to use |
|---|---|---|
| **Action completeness** | Are trigger, preconditions, permission, impact bound, stop, and verification present? | Detect action cards missing fields. |
| **Permission clarity** | Does the operator know role/scope/approval? | Reduce generic admin rights and access delays. |
| **Precondition pass rate** | How often are actions blocked by preconditions? | Find drift or poor design. |
| **Scope variance** | How much do actual targets differ from preview? | Detect bad selectors/automation. |
| **Abort rate** | How many actions are halted by safety gates? | Do not assume bad; review whether guards work. |
| **Verification completeness** | Is post-action evidence present? | Prevent conclusions based on command exit status. |
| **Rollback readiness** | Has rollback/forward-fix been tested? | Assess actual reversibility. |
| **JIT expiry compliance** | Are emergency privileges revoked on time? | Control privilege drift. |
| **Runbook exercise pass** | Do responders execute accurately in game days? | Check operability. |
| **Action-induced impact** | Side effects caused by the action? | Improve guardrails and impact bounds. |

### 31.1. Do not reward “zero aborts”

An abort can be a good outcome if preconditions fail or targets are wrong. Do not use a low abort rate as a standalone KPI; examine false aborts, missed guards, and outcomes together.

### 31.2. Review by action class

Class C/D require reviewing:

- Approval paths.
- Scope boundaries.
- Permissions/JIT/break-glass.
- Stop/rollback.
- Independent verification.
- Audit completeness.

### 31.3. Post-use review

After an important action, ask:

- Did the action hit the right target?
- Were permissions sufficient and least-privileged?
- Did preview match actual?
- Were there unexpected side effects?
- Were stop conditions appropriate?
- Was verification sufficient?
- Did the runbook miss steps or cause delays?

## 32. Lifecycle of a runbook action

An action should be managed like a control with an owner and lifecycle.

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Reviewed: Technical and risk review
    Reviewed --> Tested: Lab / staging / game day
    Tested --> Approved: Owner sign-off
    Approved --> Active: Published with access policy
    Active --> UnderReview: Incident / change / expiry
    UnderReview --> Active: Revalidated
    UnderReview --> Deprecated: Unsafe or obsolete
    Deprecated --> Draft: Redesign
    Active --> Suspended: Safety issue
    Suspended --> UnderReview: Investigation complete
~~~

### 32.1. Ownership

Each action card needs:

- Content owner.
- Technical approver.
- Operational owner.
- Permission/policy owner.
- Last tested date.
- Next review date.
- Supported service/version/scope.

### 32.2. Triggers for review

- Incident/near miss using the action.
- Service architecture/deployment change.
- Permission model changes.
- Dependency/provider contract changes.
- Runbook command/API deprecated.
- Action had unexpected side effects.
- Owner or on-call model changes.
- JIT/break-glass policy updated.

### 32.3. Deprecation

If an action is no longer safe:

- Mark suspended/deprecated.
- Notify on-call and incident commanders.
- Remove from automation menus if present.
- Preserve history and reason.
- Provide a safe alternative.
- Re-enable only after test/approval.

## 33. Action card design checklist

### Content and conditions

- [ ] Purpose/failure mode clear?
- [ ] Trigger includes signal, scope, and time window?
- [ ] Required preconditions separated from recommended checks?
- [ ] Expected effect and side effects stated?
- [ ] Action class/risk level identified?

### Identity, permissions, and approvals

- [ ] Actor/role clear?
- [ ] Resource/action/namespace/region scope minimized?
- [ ] Human identity and workload identity separated?
- [ ] Approval bound to exact target/scope?
- [ ] JIT/break-glass have expiry and audit?
- [ ] Separation of duties matches risk?

### Blast radius and execution

- [ ] Target allowlist/selector previewed?
- [ ] Max object/record/region/tenant/percentage defined?
- [ ] Concurrency/rate/time/cost budget defined?
- [ ] Dry-run limitations documented?
- [ ] Idempotency/execution ID/checkpoint appropriate?
- [ ] No wildcards or destructive defaults?

### Safety and recovery

- [ ] Stop/abort conditions measurable?
- [ ] Rollback/forward-fix described?
- [ ] Verification has expected result?
- [ ] Data/user invariants protected?
- [ ] Side effects and temporary states have owner/expiry?
- [ ] Audit/evidence stored securely?

### Lifecycle

- [ ] Owner/reviewer/tester clear?
- [ ] Action has been exercised?
- [ ] Version/scope/last-tested date recorded?
- [ ] Review trigger and deprecation path exist?

## 34. Self-check exercises and answers

### Exercise 1 — Rewrite an action

“Restart payment” is the only instruction in the runbook. What needs to be added?

**Answer:** Target deployment/region/namespace, trigger, preconditions, actor/permission/approval, replica limit, stop conditions, rollback, and verification.

### Exercise 2 — Least privilege

On-call needs to restart one deployment but is granted `cluster-admin`. What is wrong with this permission design?

**Answer:** Scope is too broad. A role limited to resource/action/namespace and duration is needed per the platform's permission model.

### Exercise 3 — Approval scope

Service owner approves failover for region A. The operator switches to region B because region A is unavailable. Is the old approval still valid?

**Answer:** Not by default. Target/scope changed, so re-evaluation and appropriate approval are required.

### Exercise 4 — Break-glass

A responder uses a shared admin account to save time. What are the risks?

**Answer:** Loss of attribution/audit, credential sharing, and uncontrolled privilege. Use individual identity, MFA, and scoped/expiring emergency grants.

### Exercise 5 — Blast radius

Is “Scale up a bit” clear enough?

**Answer:** No. State current/max replicas, region/tenant, concurrency, downstream headroom, and stop thresholds.

### Exercise 6 — Wildcard

A selector matches 42 pods instead of the expected 4 pods. What is the right action?

**Answer:** Do not execute. Check labels/scope, fix the selector, and re-preview; do not proceed on assumptions.

### Exercise 7 — Dry-run

Server-side dry-run passes. Can we conclude the runtime action is safe?

**Answer:** No. Dry-run only checks partial validation; scheduling, capacity, concurrency, dependencies, and canary must still be evaluated.

### Exercise 8 — Command timeout

A restart command times out while the terminal disconnects. Should you re-run immediately?

**Answer:** No. Check resource state/audit/execution ID and partial side effects; verify idempotency before retrying.

### Exercise 9 — Scale out

Queue backlog is growing while the provider is throttling. Should you double worker replicas?

**Answer:** Not without checking downstream headroom. It may worsen throttling/retries; check bottlenecks and concurrency budgets.

### Exercise 10 — Replay

Queue replay lacks a stable key/checkpoint. What is the risk?

**Answer:** Duplicate side effects, lost processing position, and unsafe retries. Idempotency/deduplication, checkpoints, rate limits, and stop conditions are required.

### Exercise 11 — Database failover

Candidate has unknown replication lag. Can you force promote?

**Answer:** Not under a routine runbook. Unknown replication state is a precondition failure; DBA/data authority must evaluate RPO and risk.

### Exercise 12 — Temporary permission

JIT access remains active after the incident ends. What needs to be done?

**Answer:** Revoke immediately or let expiry policy auto-revoke, verify the grant is revoked, and record the audit.

### Exercise 13 — Stop condition

Healthy replicas drop below the floor mid-restart. What should the operator do?

**Answer:** Stop further steps, hold a safe state, notify the IC/service owner, and evaluate rollback/recovery.

### Exercise 14 — Rollback

A feature flag is re-enabled, yet the user journey still fails. Has rollback succeeded?

**Answer:** Not enough. Check effective flag, cache/config propagation, in-flight state, downstream, and user journeys.

### Exercise 15 — Audit

The runbook records “operator executed successfully” without target/approval/time. What is missing?

**Answer:** Actor, action ID/version, incident, approval, exact target, timestamp, preview, before/after, result, and evidence.

### Exercise 16 — Read-only

A read-only query returns payment data containing PII. Can the output be shared in the incident channel?

**Answer:** Not by default. Follow access/data minimization, mask or aggregate, and link to an access-controlled store.

### Exercise 17 — Permission denied

An operator gets permission denied on another namespace. Should they request `cluster-admin`?

**Answer:** No. Verify target/ownership; if the target is valid, request a scoped/JIT role through the approval path.

### Exercise 18 — Action class

How does restarting one stateless replica differ from restarting the entire fleet?

**Answer:** Risk class and blast radius differ. Classify by consequence, remaining capacity, reversibility, and scope, not command name.

### Exercise 19 — Data cleanup

A delete command filters by date but lacks a row count preview or backup. Can it go into an incident playbook?

**Answer:** Not as a ready-to-run operation. It needs an exact range, peer review, preview, backup/restore proof, dual approval, and audit.

### Exercise 20 — Case decision

Worker lag is rising, provider throttling is high, only three replicas are healthy. Choose full restart, double scale, or controlled single stale-replica handling?

**Answer:** Insufficient data to run immediately. Verify in-flight work, capacity floor, and exact stale targets. If preconditions pass, handle one replica at a time within bounds, hold concurrency, with approval/stop/verification; do not full-restart or blindly scale.

## 35. Conclusion

**An action runbook is only safe when the executor knows the exact conditions, permissions, targets, impact bounds, and verification methods.** Document triggers/preconditions, expected effects, side effects, and risk class; grant permissions by identity/action/resource/scope/time; bind approvals to exact targets and decision authority.

Bound blast radius by service, region, tenant, percentage, object count, rate, concurrency, time, and cost. Use preview/dry-run while understanding their limits; design idempotency/checkpoints for retryable operations; define stop/abort, rollback, and post-action verification before running. Keep complete audits, protect secrets/data, and revoke emergency permissions upon completion.

A runbook is not just a list of commands. It is an **operational contract with clear bounds and accountability**: who may do what, under what conditions, within what scope, up to what maximum impact, and what evidence permits proceeding. When action cards are reviewed, exercised, and updated as systems evolve, responders can act quickly while keeping blast radius under control.
