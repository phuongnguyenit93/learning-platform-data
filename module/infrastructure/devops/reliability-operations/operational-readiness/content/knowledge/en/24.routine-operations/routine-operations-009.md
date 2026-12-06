# Assessing Automation Risk and Emergency Stop Capabilities

Automated tasks reduce repetitive work, speed up response times, and promote consistent operations. However, an automation with broad permissions or running on a schedule can repeat mistakes faster than humans: accidentally deleting resources, restarting continuously, exceeding request quotas, deploying bad releases, or applying changes across multiple regions simultaneously. When automation produces unintended impact, operations teams must know how to block future runs, halt or safely drain in-flight work, and verify that the system has stopped causing effects.

Assessing automation risk must examine the actions automation can take, its permissions, blast radius, trigger conditions, retry behavior, reversibility, and required dependencies. Emergency stop capabilities (emergency stop or kill switch) must be designed before automation enters production, have authorized activators, operate even when primary tooling fails, and be tested periodically.

Within the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, automation is part of production operations. Service Owners must prove that automated tasks have owners, guardrails, telemetry, runbooks, least privilege, and stop/recovery methods. The Operational Readiness Review (ORR) must inspect evidence of risk assessments, failure-mode testing, the ability to stop both triggers and in-flight executions, and post-stop verification. A “Stop” button on a UI is insufficient if workers continue executing already-dispatched commands.

## 1. Scope and Lifecycle of an Automated Task

An automated task is a program, workflow, or control mechanism executing actions based on a schedule, event, system state, or rule decision. It may run once, periodically, or continuously.

### 1.1. Common automation types

| Type | Examples | Typical risks |
|---|---|---|
| Scheduled job | Backups, cleanup, reporting, data sync | Wrong timing, overlapping runs, processing excessive data |
| Event-driven workflow | Message handling, webhooks, event streams | Duplicate/out-of-order events, retry storms, poison events |
| Auto-remediation | Pod restarts, replica scaling, credential rotation | Remediation loops, masking root causes, amplifying load |
| Deployment automation | CI/CD, canary, rollout, rollback | Broad releases, deploying wrong artifacts or configs |
| Infrastructure automation | IaC apply, autoscaling, network policies | Mass resource changes, drift, state conflicts |
| Data lifecycle task | Retention, archiving, deletion, migration | Data loss, wrong scope deletion, retention breaches |
| Vendor integration | Syncs, payments, notifications, external API calls | Quota exhaustion, duplicate side effects, vendor dependencies |
| Security automation | IP blocking, account locking, key rotation | Locking out legitimate users, losing operational access |

### 1.2. Lifecycle model

An automation typically moves through these stages:

1. **Trigger:** schedule, event, metric, webhook, or user action.
2. **Validation:** verifying source, inputs, scope, and run conditions.
3. **Admission:** deciding whether to allow start or defer/reject.
4. **Execution:** performing one or more actions.
5. **Retry/continuation:** retrying, resuming from checkpoints, or branching.
6. **Completion:** recording outcomes and releasing resources.
7. **Verification:** checking final state and service impact.
8. **Audit:** storing actor, input, decision, output, version, and timestamps.

A kill switch must cover this entire lifecycle. Blocking new triggers without stopping in-flight executions may not suffice; stopping workers while the scheduler keeps queueing new jobs also falls short.

### 1.3. Defining automation boundaries

For each task, document:

- Name, ID, version, and source repository/artifact.
- Service, environment, region, tenant, and resource scope.
- Triggers and activation conditions.
- Commands/APIs or side effects it can perform.
- Identity and permissions used by the task.
- Internal and external dependencies.
- Cadence, concurrency, timeouts, and retry policies.
- Inputs/outputs and state storage locations.
- Owner, operator, approver, and on-call.
- How to pause, stop, resume, roll back, and disable.

Without knowing which automations can run and under which permissions, the organization cannot fully assess risk or guarantee emergency stops.

## 2. Identifying Risk by Action and Impact Scope

Never judge automation solely by its name or intent. A “cleanup” job can wipe production data; a “self-healing” workflow can restart an entire service; a “read-only” script can access and expose sensitive data.

### 2.1. Action classification

| Action category | Examples | Key concerns |
|---|---|---|
| Read-only | Status queries, report generation, health checks | Read permissions, sensitive data, query load |
| Reversible mutation | Bounded scaling, feature flag toggles | Scope, concurrency, reversal conditions |
| Disruptive mutation | Restarts, rollouts, traffic shifts, credential rotation | Availability, sessions, capacity, dependencies |
| Destructive action | Resource/data deletion, queue purging, key revocation | Recoverability, backups, scope verification |
| External side effect | Payments, emails, webhooks, vendor APIs | Idempotency, duplicates, contracts, and reconciliation |
| Security-sensitive action | Disabling accounts, policy edits, network blocking | Erroneous lockouts, losing access paths, auditing |

An automation can combine multiple action types. Assess it by its highest-risk action and the chain of side effects it can trigger.

### 2.2. Defining blast radius

Blast radius is the maximum scope affected if automation misfires or runs away. Examine:

- One resource or an entire namespace/account?
- One instance or all replicas?
- One tenant or all tenants?
- One region or multiple regions?
- One queue/partition or the entire pipeline?
- One record or millions of records?
- One service or shared dependencies?
- One run or all subsequent scheduled runs?

Constrain blast radius using allowlists, narrow selectors, batch sizes, concurrency caps, tenant quotas, region scoping, and impact-based approvals. Never use wildcards when a task targets a specific resource set.

### 2.3. Distinguishing single-run vs. cumulative scale

A small action can pose major risk when repeated frequently. For instance, deleting 100 records per cleanup run looks safe, yet if the filter is wrong and it runs every minute, large volumes of data may be wiped before detection.

Evaluate:

- Executions per hour/day.
- Max resources or records per run.
- Max cumulative changes within a time window.
- Rate of generating external side effects.
- Detection time and time required to stop.
- Maximum concurrent executions.

## 3. Writing Automation Risk Statements

Describe risks by cause, event, and impact rather than vague statements like “automation is dangerous” or “needs a kill switch.”

### 3.1. Cause-event-impact structure

~~~text
Because of [condition, design flaw, or control limit],
the automation may [undesired action/event],
leading to [impact on users, data, or operations].
~~~

Example:

“Because auto-remediation uses lagged metrics and has no restart cap, during dependency slowdowns it may continuously restart checkout pods, reducing capacity and raising error rates across the entire service.”

Another example:

“Because the cleanup job selects by mutable labels without a dry-run/approval step, it may accidentally delete active production resources, causing service disruption and loss of configuration data.”

### 3.2. Specifying conditions and consequences

A risk statement should answer:

- Which triggers could invoke an erroneous action?
- Which inputs or telemetry could be wrong, stale, or spoofed?
- Which permissions allow the automation to cause impact?
- Can concurrent or looping executions happen?
- What happens to in-flight executions when a stop is requested?
- How long can consequences persist after automation stops?
- What manual actions or data recovery are needed?

### 3.3. Separating automation faults from underlying system faults

Automation may be triggered by a genuine incident yet make the incident worse. For example, high CPU is the initial signal; the autoscaler adds replicas; database connections exceed limits; health checks then fail and remediation keeps restarting pods. Document both the underlying system risk and the risk added by automated responses.

## 4. Assessing Likelihood, Impact, and Reversibility

Automation risk depends on false-trigger probability, input quality, permissions, scope, and the ability to detect/halt before widespread impact.

### 4.1. Assessment dimensions

| Dimension | Question |
|---|---|
| Likelihood | How often can misfires, bugs, abnormal data, or duplicate runs occur? |
| Impact | If an action goes wrong, how are users, data, security, and SLOs affected? |
| Blast radius | How many resources, tenants, regions, or dependencies can be impacted? |
| Reversibility | Can it be fully undone? Are there irreversible side effects? |
| Detectability | Can deviations be caught before impact spreads? |
| Stopability | Can triggers and executions be blocked within target time? |
| Autonomy | Does automation decide follow-on actions without human input? |
| Dependency | Do the kill switch, identity, network, or control plane depend on the failing system itself? |

### 4.2. Risk tier classification

Tiers can dictate control rigor:

| Tier | Characteristics | Reference minimum controls |
|---|---|---|
| Low | Read-only or minor changes, narrow scope, easily reversible | Owner, logs, load limits, and outcome verification |
| Medium | Scoped mutations, rollbackable | Preconditions, least privilege, dry-run/canary, alerts, and stop procedure |
| High | Significant production impact, side effects, or many resources | Approval, blast-radius cap, rate/concurrency limits, independent kill switch, recovery tests |
| Critical | Potential data loss, wide impact, safety/security risk, or irreversible | Policy approvals, dual control where suited, staged execution, explicit confirmation, tested emergency stop, and recovery evidence |

Actual tiers must follow organizational policy. Never downgrade a tier simply because automation runs autonomously or has existed for a long time.

### 4.3. Evaluating reversibility

Distinguish:

- **Fully reversible:** prior state can be restored with data and configuration intact.
- **Conditionally reversible:** requires backups, checkpoints, versions, or compensating actions.
- **Partially reversible:** partial restoration is possible, yet external side effects cannot be fully recalled.
- **Irreversible:** actions cannot be undone, such as sent notifications, settled payments, or deletions lacking valid backups.

Do not treat “has a rollback command” as proof of full reversibility. Test recovery and verify data/behavior.

### 4.4. Recording uncertainty

If it is unknown where an in-flight execution can stop, whether an external API is idempotent, or which identity the kill switch relies on, document that as an evidence gap. Never assume safety solely because no incident has happened yet.

## 5. Guardrails Before Automation Runs

Guardrails constrain actions and keep automation within accepted risk bounds. Guardrails must be enforced at runtime, not merely written in documentation.

### 5.1. Validating triggers and inputs

Before starting:

- Verify trigger source and caller signature/identity.
- Validate input schemas, types, and values.
- Reject missing, stale, out-of-range, or unknown inputs.
- Deduplicate events via event IDs/idempotency keys.
- Verify environment, tenant, region, and resource scope.
- Inspect system state before acting.
- Confirm deadlines and business conditions remain valid.

Never act on stale telemetry for high-impact remediation without freshness checks.

### 5.2. Least privilege and separation of duties

Each automation should have a dedicated identity with minimal permissions:

- Access only required resources.
- Hold only required actions, avoiding global admin rights.
- Separate read/evaluation permissions from mutation permissions where suitable.
- Use short-lived credentials or workload identities instead of static secrets.
- Prevent jobs from modifying their own policies or escalating privileges.
- Audit every action and credential usage.

High-risk tasks may require independent approval or dual control. The automation author should not default to being the sole approver for production permissions.

### 5.3. Rate limits, concurrency, and batch sizes

Bound:

- Concurrent executions.
- Resources processed per batch.
- Requests per second sent to dependencies.
- Total mutations per time window.
- Rollout or traffic-shift velocity.
- Remediation attempts on the same resource.

Limits must reflect dependency capacity and blast radius. For instance, 10 requests/second per worker becomes 500 requests/second across 50 workers.

### 5.4. Timeouts, retries, and circuit breakers

Retries must define:

- Retryable vs. permanent errors.
- Maximum retry attempts.
- Exponential backoff and jitter.
- Overall deadline.
- Idempotency or deduplication.
- Stop conditions when dependencies degrade.

Never retry immediately or indefinitely. For external side effects like payments, emails, or provisioning, verify state before retrying on ambiguous responses.

### 5.5. Dry-run, canary, and staged rollouts

For mutations:

1. Run validation and dry-run if supported by tooling.
2. Test on representative data or resources in an appropriate environment.
3. Execute on a small cohort/canary.
4. Check SLIs, error rates, capacity, and side effects.
5. Expand only if guardrails hold.
6. Auto-stop if stop conditions trigger.

Dry-runs do not prove all side effects are safe. Canaries are also unrepresentative if remaining data, tenants, or dependencies differ significantly.

## 6. Designing Emergency Stops and Kill Switches

An emergency stop is a procedure or mechanism that prevents automation from continuing to cause impact when signs of runaway behavior appear. A kill switch is a technical mechanism that propagates stop state to schedulers, controllers, or workers. Both require operational procedures, owners, and testing.

### 6.1. Stopping at different layers

Not every situation requires killing all automation. Distinguish:

| Stop layer | Effect | Examples |
|---|---|---|
| Disable trigger | Stops accepting new schedules/events | Pause cron, disable webhook subscription |
| Stop admission | Stops accepting new executions | Reject new jobs when risk state is STOPPED |
| Cancel queued work | Cancels or quarantines pending work | Move pending jobs to cancelled |
| Cancel in-flight | Requests running executions to stop | Cancellation token, signal, or worker API |
| Safe drain | Stops new work, lets current safe step finish | Finish active transaction before stopping |
| Revoke capability | Revokes credentials/permissions or blocks APIs | Disable service identity or network egress |
| Global disable | Halts a group of automations or the whole platform | Platform-level kill switch |

Pausing a scheduler does not necessarily cancel already-enqueued jobs. Sending a cancellation request does not guarantee the process stopped. Runbooks must state which layers are stopped and how to verify.

### 6.2. Defining stop semantics

Each automation must define:

- Immediate stop or safe drain?
- May the current transaction complete?
- Do checkpoints exist to resume later?
- Are pending jobs retained, cancelled, or quarantined?
- Do external side effects require reconciliation?
- Does stopping release locks, leases, connections, and resources?
- What happens if a worker misses the stop signal?

For operations that corrupt data if interrupted mid-flight, immediate termination can be riskier than safe drain. For mass deletions or bad traffic shifts, block the next step immediately and terminate execution if needed. Choose semantics per workflow rather than one rule for all.

### 6.3. Independent control paths

A kill switch should not rely solely on the same workflow or control plane that automation could break. Consider:

- Can it activate if the primary scheduler or worker fails?
- Does it depend on an identity provider, DNS, network, or region currently experiencing an outage?
- Is there an independent, protected administrative channel?
- Can stops target by automation ID, service, environment, or global scope?
- Can it activate via a backup method if primary UI/API goes down?

Independence does not mean skipping authentication. Emergency stops still require identity, permissions, auditing, and guardrails; simply avoid total reliance on the exact component being impacted.

### 6.4. Fail-safe behavior when the control plane is unreachable

If workers cannot verify permission to run, define safe behavior. For destructive or high-impact automations, usually halt new work or revert to restricted mode when leases/authorizations expire. For critical safety-preserving tasks, a different policy may apply.

Specify clearly:

- Lease/permit duration and refresh rules.
- Behavior when the kill-switch service is unreachable.
- Behavior when stop state is stale or unknown.
- How new workers are prevented from ignoring stop state.
- How states synchronize once the control plane recovers.

Do not default blindly to fail-open or fail-closed for all automations. Base the decision on consequences of continuing vs. consequences of stopping.

### 6.5. Preventing unintended resumption

After stopping, automation must not restart automatically just because a scheduler reboots, a deployment rolls out, or old queue messages remain.

Design must enforce:

- Persistent `STOPPED` state storage.
- Resume as an explicit, authorized action.
- Every stop/resume logs actor, timestamp, and reason.
- State checks before every execution or batch.
- Generations/epochs or versions so stale workers cannot honor expired run permits.
- Old jobs triaged: cancel, quarantine, revalidate, or controlled resume.

## 7. Emergency Stop Operational Procedure

Runbooks must be clear enough for on-call staff to halt automation under pressure without reading code or guessing commands.

### 7.1. When to stop

Triggers may include:

- Automation mutating out of scope or exceeding batch/rate limits.
- Error rates, latency, or SLOs degrading after automation runs.
- Abnormal surges in retries or executions.
- Data deleted, duplicated, or corrupted in state.
- Signs of automation credential or identity abuse.
- Kill switch, audit, or telemetry failures.
- Dependencies overloaded by automation.
- Inability to verify the current execution is safe.
- Direct order from the Incident Commander or authorized role.

### 7.2. Emergency stop steps

1. **Identify automation:** ID, version, owner, environment, trigger, and scope.
2. **Assess impact:** resources, tenants, regions, data, and dependencies affected.
3. **Prevent new work:** disable triggers and stop admission.
4. **Handle queue:** quarantine or cancel pending jobs per policy.
5. **Halt in-flight execution:** issue cancellation or enter safe drain per semantics.
6. **Block access if needed:** revoke/rotate credentials or block harmful capabilities per incident decision.
7. **Verify:** zero new executions, active workers halted or safely draining.
8. **Preserve evidence:** execution IDs, logs, actors, commands, timestamps, and resource diffs.
9. **Recover:** assess data/side effects, roll back, or reconcile.
10. **Hold stopped state:** do not resume until reviewed and approved.

### 7.3. Stop decision table

| Situation | Initial action | Preconditions before resume |
|---|---|---|
| Trigger spawns duplicate jobs | Disable trigger, deduplicate/quarantine queue | Fix trigger and test idempotency |
| Out-of-scope mutations | Stop admission, cancel/safe-drain, revoke capability if needed | Verify scope, permissions, and tests |
| Overloaded dependency | Pause producer/worker, cap concurrency | Dependency healthy and rate limits confirmed |
| Faulty data mutations | Stop further executions, preserve audits and snapshots | Data owner assesses impact; restore/reconcile done |
| Suspected credential exposure | Disable identity/credential per incident policy | Credential rotated, access reviewed, and audit complete |
| Kill-switch service unavailable | Use approved emergency path, isolate execution if needed | Control plane and worker acknowledgments verified |

### 7.4. Verifying actual stop

Never treat clicking “Stop” or receiving a 200 API response as proof. Verify:

- Scheduler emits no new triggers.
- Admission layer rejects new executions.
- Queues stop delivering jobs to consumers outside policy.
- Workers confirm cancellation or safe-drain completion.
- No active processes/leases remain executing mutations.
- Credentials or capabilities are blocked if required.
- Audit logs record stop requests and results.
- SLIs, resources, and dependencies show no ongoing automation impact.

If worker stop cannot be confirmed, treat state as `UNKNOWN` and continue containment per runbook; do not declare the stop successful.

## 8. Architecting Automation for Stoppability

Stoppability must be built into runtime and workflows rather than relying on operators manually killing processes.

### 8.1. Execution state machine

A simple state machine:

~~~mermaid
stateDiagram-v2
    [*] --> DISABLED
    DISABLED --> ENABLED: approved enable
    ENABLED --> QUEUED: trigger accepted
    QUEUED --> RUNNING: admission granted
    RUNNING --> DRAINING: safe stop requested
    RUNNING --> CANCELLING: immediate cancel requested
    DRAINING --> STOPPED: safe checkpoint reached
    CANCELLING --> STOPPED: worker confirms cancellation
    ENABLED --> STOPPED: emergency stop
    QUEUED --> CANCELLED: queue cancelled
    STOPPED --> ENABLED: approved resume
    CANCELLED --> [*]
    STOPPED --> [*]
~~~

Actual states may be richer, yet must distinguish a stop request sent from a confirmed stop. If a worker dies or loses connectivity, state must not transition automatically to `STOPPED` solely upon timeout.

### 8.2. Cooperative cancellation

Workers should poll cancellation signals at safe boundaries:

- Before starting a batch.
- Before mutations or external API calls.
- After every checkpoint.
- Before retries.
- Before expanding to the next resource/tenant/region.
- Before committing or acknowledging work.

For committing transactions, define whether to abort or complete and reconcile. Never terminate processes arbitrarily if doing so leaves data inconsistent.

### 8.3. Leases and fencing tokens

For distributed workers, short-lived leases authorize execution for bounded intervals. Workers must renew leases and stop when leases expire or generations become invalid.

Fencing tokens/epochs let target systems reject operations from stale workers after authority was transferred or revoked. Sending a stop signal to a worker alone is insufficient if a network-partitioned worker keeps writing to resources.

### 8.4. Multi-level kill switches

Support targeting:

- One specific execution.
- One automation/job ID.
- One automation type or version.
- One service/environment.
- One region/tenant/queue.
- The entire automation platform.

Prefer the narrowest scope that resolves the incident. Global stops require higher authority, strict auditing, and rehearsed activation procedures.

### 8.5. Avoiding making the kill switch a single point of failure

Evaluate:

- Is the kill-switch API highly available?
- Are local caching/enforcement or lease timeouts present?
- Does an independent emergency path exist?
- Do workers fail safely if unable to read stop state?
- Can credentials or network egress be revoked as last-resort containment?
- Who reconciles state once the control plane returns?

A single control plane can introduce common-mode failure. Yet adding uncontrolled kill switches creates overly broad privileges and inconsistent states. Design one authoritative state source with replication and tested backup paths.

## 9. Auditing, Observability, and Automation Alerts

Operations teams need visibility into what automation is running, why it ran, its impact scope, and whether stop requests took effect.

### 9.1. Execution records

Each execution should record:

- Automation ID and version/hash.
- Execution ID, trigger ID, and correlation ID.
- Actor or workload identity.
- Environment, service, region, tenant, and resource scope.
- Sanitized inputs or secure references.
- Accepted, started, checkpointed, and completed timestamps.
- Actions/side effects and results.
- Retry counts, timeouts, and dependency responses.
- Stop requests, cancellation acknowledgments, and final state.
- Approval/change/incident IDs if applicable.

### 9.2. Metrics to monitor

| Group | Metrics | Purpose |
|---|---|---|
| Trigger | Trigger rate, rejected triggers, duplicate triggers | Detect abnormal activation |
| Execution | Running, queued, duration, concurrency | Understand resource consumption |
| Outcome | Success, failure, partial completion | Catch errors or incomplete runs |
| Mutation | Resources changed, records processed, external calls | Track impact scope and velocity |
| Retry | Attempts, backoff, exhausted retries | Detect retry storms |
| Guardrail | Rate/concurrency caps hit, scope validation failures | Confirm limits are actively enforced |
| Stop | Stop requests, ack latency, active executions post-stop | Measure real stopping capability |
| Recovery | Rollbacks, reconciliations, manual interventions | Assess recovery cost and duration |

Avoid high-cardinality IDs in metric labels. Keep execution IDs and resource-level details in logs/traces.

### 9.3. Actionable alerts

Alerts should fire when:

- Executions exceed baseline or max concurrency.
- An automation mutates past rate/batch limits.
- Failure/retry rates spike rapidly.
- Jobs exceed deadlines or stall without progress.
- Stop requests go unacknowledged by workers within target time.
- Executions still produce side effects after reaching `STOPPED`.
- Kill-switch APIs or audit pipelines become unavailable.
- Automation alters resources outside allowlists.
- Dependencies become overloaded in correlation with jobs.

Alerts for stop failures must route to on-call staff authorized for containment. An alert going only to the automation author’s inbox is inadequate during incidents.

## 10. Example: Assessing Pod-Restart Auto-Remediation

Suppose a controller restarts pods automatically after repeated readiness probe failures.

### 10.1. Risk scenario

Because readiness signals can be impacted by dependency outages, the controller may continuously restart pods of a service slowed down by the database, cutting capacity and creating connection storms against the database.

### 10.2. Controls

- Restrict actions to allowlisted namespaces and deployments.
- Cap pod restarts per service per time window.
- Enforce a cooldown after each remediation.
- Cap retries on the same pod.
- Do not restart while a deployment is rolling out or a node is draining.
- Monitor database latency and connection saturation.
- Halt remediation when SLO or dependency guardrails breach.
- Provide kill switches by controller ID and by service.

### 10.3. Emergency stop

When restarts exceed thresholds:

1. Disable trigger/controller admission.
2. Cancel queued pending jobs.
3. Active workers check cancellation before the next restart.
4. Confirm zero new restart requests.
5. Check pod availability, error rates, and database connections.
6. Hold the controller in `STOPPED` while investigating.

### 10.4. Resume criteria

Resume only once root cause is understood, cooldowns and retry limits are verified, dependencies recover, canary remediation passes, and owner/approver confirm. Never resume simply because pod counts returned to normal.

## 11. Example: Scheduled Data-Deletion Cleanup

A cleanup job deletes expired data per retention policy. Mistakes in filters or time zones can delete data still required.

### 11.1. Pre-run controls

- Pre-query to count and sample records slated for deletion.
- Verify retention cutoffs, time zones, and data classes.
- Process only small partitions or batches.
- Allowlist tables/schemas and ban wildcard scopes.
- Require approval for production purges or batches above thresholds.
- Ensure backup/restore evidence matches data criticality.
- Store execution manifest and expected record counts.

### 11.2. Stop semantics

If a stop is requested mid-batch:

- Do not start the next batch.
- Complete or roll back the current transaction per database semantics.
- Record deleted counts and checkpoint.
- Hold job in `STOPPED`; do not auto-continue from scheduler.
- Trigger reconciliation/restore assessment before resuming.

### 11.3. Post-drill evidence

Teams must prove stop requests blocked the next batch, active transactions terminated safely, actual counts matched execution manifests, and data is restorable within defined RPO/RTO.

## 12. Example: Deployment and Traffic-Shifting Automation

Deployment automation may roll out new images, shift canary traffic, and expand across the entire fleet.

### 12.1. Guardrails

- Artifacts verify signatures and versions.
- Environments, clusters, and namespaces are confirmed.
- Canary scope and max traffic shares are bounded.
- SLI/error-rate/latency guardrails apply.
- Never deploy while dependencies or capacity are degraded.
- Rollout timeouts and stop conditions exist.
- Rollback revisions and data compatibility are verified.

### 12.2. Emergency stop

Stopping can pause rollouts, halt traffic increases, cancel unstarted stages, and hold current traffic splits. If a release causes impact, the Incident Commander may order rollback per runbook. Stopping the pipeline does not automatically roll back images or undo database migrations.

### 12.3. Verification

- No new stages launch.
- Controller confirms rollout is paused/stopped.
- Traffic stops increasing.
- Replicas and capacity stabilize.
- SLIs and synthetic tests are watched.
- If rolled back, verify both application state and data compatibility.

## 13. Example Policy Configuration for Automation

The YAML snippet illustrates guardrails and stop behavior. This is not a specific platform’s schema.

~~~yaml
automation:
  id: checkout-auto-remediation
  owner: checkout-platform
  environment: production
  scope:
    namespaces:
      - checkout
    allowed_resources:
      - deployment/checkout
  execution:
    max_concurrency: 1
    max_actions_per_hour: 3
    timeout: 120s
    max_retries: 1
    backoff: 30s
  guardrails:
    require_fresh_signal: true
    max_pods_per_action: 1
    cooldown: 10m
    stop_on_slo_burn: true
    stop_on_dependency_saturation: true
  emergency_stop:
    enabled: true
    scope: automation
    cancel_queued: true
    in_flight_behavior: safe_checkpoint
    acknowledgement_timeout: 15s
    require_approved_resume: true
  audit:
    record_execution_id: true
    record_actor: true
    record_resource_changes: true
~~~

Values are examples only. Owners must calibrate limits to capacity, workloads, service tiers, and action semantics. Test both kill-switch control-plane disconnection and workers failing to acknowledge on time.

## 14. Testing Emergency Stop Capabilities

Kill switches must be tested as an operational capability, not merely by checking a UI button or API endpoint.

### 14.1. Test scenarios

| Scenario | How to test in a controlled environment | Outcome to prove |
|---|---|---|
| Stop before execution | Trigger job, then stop before worker picks it up | Job never starts |
| Stop while queued | Enqueue multiple pending jobs, then stop | Pending jobs cancelled/quarantined per policy |
| Stop in-flight | Worker sits at a stoppable checkpoint | Zero new mutation steps past checkpoint |
| Safe drain | Uninterruptible transaction | Transaction closes safely, next batch never opens |
| Worker disconnected | Sever control-plane path in test | Lease/timeout drives worker to defined fail-safe behavior |
| Kill-switch service down | Make control endpoint unavailable | Emergency path or local safety policy activates |
| Stale worker | Keep old worker running after stop/resume generation shifts | Fencing prevents stale worker from continuing mutations |
| Scheduler restart | Reboot scheduler while automation is `STOPPED` | Triggers do not self-reenable |
| Queue replay | Stale jobs remain upon resume | Jobs are revalidated, deduplicated, or quarantined |
| Credential compromise | Revoke automation identity | Workers cannot act with old credentials |
| Audit failure | Make audit sink unavailable in test | High-risk automation halts or follows defined policy |
| Global stop | Trigger approved global stop | Exact scope, no unintended side effects, and audited |

### 14.2. Measuring stop latency

Record timestamps:

- T0: stop request accepted.
- T1: scheduler/admission halts new executions.
- T2: queue cancelled or quarantined.
- T3: worker receives cancellation.
- T4: execution reaches `STOPPED` or safe-drain complete.
- T5: verified zero new side effects.

Compare stop latency against potential impact. For bulk data deletion, several minutes may be too slow; for read-only reporting, longer latency may be acceptable.

### 14.3. PASS/FAIL criteria

PASS when:

- Triggers and admission stop within target time.
- Pending jobs are handled per policy.
- In-flight jobs stop or drain per semantics.
- Stale workers cannot continue mutations after losing authority.
- Zero new executions occur while `STOPPED`.
- Audits capture actor, reason, timestamp, and outcome.
- Resume requires authority and revalidation.
- SLIs, data integrity, and dependencies are verified post-test.

FAIL or UNKNOWN when stop requests are accepted without acknowledgments, workers keep running, queues keep dispatching, or stopping side effects cannot be proven. Keep automation disabled and follow the incident runbook.

## 15. Runbook for Runaway Automation

Runbooks must give concrete execution paths by automation ID and environment. Do not ask on-call staff to hunt for processes or manually patch database state during incidents.

### Step 1: Identify automation and impact

Record automation ID/version, execution ID, actor, trigger, resource scope, active execution count, mutation rate, and affected services/tenants.

### Step 2: Block new executions

Disable triggers, pause schedulers, or stop admission via tested mechanisms. Confirm via metrics and execution lists that zero new jobs are accepted.

### Step 3: Stop or drain running executions

Follow defined stop semantics. If workers fail to acknowledge within timeout, escalate to platform/on-call and use approved containment paths. Never kill processes arbitrarily if doing so can leave transactions or data corrupted.

### Step 4: Isolate capabilities

If automation continues creating side effects, consider revoking identities, rotating credentials, blocking network egress, or stripping permissions per incident policy. Assess other dependencies affected by isolation actions.

### Step 5: Preserve evidence

Save execution logs, audit events, sanitized trigger payloads, resource diffs, timestamps, worker identities, stop acknowledgments, and change/incident IDs.

### Step 6: Assess data and service health

Inspect SLIs/SLOs, resource states, data consistency, duplicate side effects, queues, and dependencies. Determine whether rollback, restore, replay, or reconciliation is needed.

### Step 7: Hold `STOPPED` state

Do not auto-resume when metrics return to normal. Require root cause, control fixes, test evidence, and approvals per policy.

### Step 8: Close incident and improve

Record impact, stop duration, mutation scope, data requiring recovery, action owners, and deadlines. Update risk registers, runbooks, and test cases.

## 16. Governance, Ownership, and Resume Authority

Emergency stops carry major operational authority. Define who can activate, who can request stops, who can authorize resumption, and who confirms completion.

### 16.1. Roles

| Role | Responsibilities |
|---|---|
| Automation Owner | Designs, maintains, tests, and monitors automation |
| Service Owner | Accountable for service impact and SLIs/SLOs |
| On-call/Operations | Detects, activates stop per runbook, and verifies |
| Incident Commander | Coordinates incidents and directs containment per authority |
| Security/IAM | Assists revoking/rotating identities and inspects audits |
| Platform Owner | Operates schedulers, worker runtimes, and kill-switch control planes |
| Approver/Risk Authority | Approves high-risk automation and authorizes resume when policy mandates |

### 16.2. Separating stop authority from resume authority

In many systems, emergency stops must be easier to trigger than resumes. On-call staff are authorized to stop under clear conditions; resuming may require owner, approver, or Incident Commander confirmation that the root cause is resolved.

Specify:

- Who can stop at each scope?
- Is prior approval needed before stopping, or post-stop notification only?
- Who can resume?
- Which technical and business conditions must pass?
- Is two-person confirmation needed for destructive/critical automations?
- What are time limits and auditing on emergency privileges?

Never build lengthy approval gates that stop on-call staff from halting damaging automation. Conversely, never let a simple stop automatically resume without review.

### 16.3. Enable/resume procedure

Before re-enabling:

- Root cause is identified and fixed.
- Code/config/versions are reviewed.
- Permissions and scope are rechecked.
- Guardrails, retries, concurrency, and stop semantics are tested.
- Pending jobs are revalidated/cancelled.
- Data consistency and side effects are reconciled.
- Owner and approver confirm.
- Canary or staged enablement with monitoring.

## 17. Evidence in the Operational Readiness Review

ORR must confirm automation operates within defined bounds and operations teams can halt it when required. Reviews must look beyond documentation or the presence of a stop button.

| Item | Evidence to inspect | Readiness questions |
|---|---|---|
| Automation inventory | ID, owner, version, triggers, scope, and actions | Do we know which automations can modify production? |
| Risk assessment | Cause-event-impact, likelihood, impact, reversibility | Are both side effects and blast radius assessed? |
| Identity/permissions | Workload identities, RBAC, secret lifecycles | Does automation have least privilege and auditing? |
| Guardrails | Allowlists, rates, concurrency, batches, timeouts, retries | Does runtime enforce limits? |
| Execution safety | Idempotency, checkpoints, dry-runs, canaries | Are duplicates and broad mutations prevented? |
| Emergency stop | Stop semantics, scope, independent paths | Can triggers, queues, and in-flight work be stopped? |
| Stop verification | Acknowledgments, active executions, side-effect metrics | Can actual cessation be proven? |
| Resume governance | Authority, revalidation, and approvals | Can automation self-resume unintentionally? |
| Observability | Execution metrics, audits, stop latency, and alerts | Can on-call spot runaway automation? |
| Recovery | Rollback, restore, reconciliation, and runbooks | Can post-stop side effects be resolved? |
| Testing | Stop-before-run, in-flight, worker partition, stale workers | Has the kill switch been tested in failure modes? |
| Ownership | Owner, on-call, platform contacts, and approvers | Who is accountable when automation fails? |

### Readiness checklist

- [ ] Complete inventory of automations running in production exists.
- [ ] Each automation has owner, version, trigger, scope, and action list.
- [ ] Risk statements capture cause-event-impact and blast radius.
- [ ] Likelihood, impact, reversibility, and uncertainty are assessed.
- [ ] Identities enforce least privilege, managed credentials, and audits.
- [ ] Triggers/inputs are validated, deduplicated, and freshness-checked.
- [ ] Rate, concurrency, batch size, timeout, and retry limits exist.
- [ ] Dry-run/canary or approval matches risk level.
- [ ] Stop semantics distinguish disabling triggers, cancelling queues, in-flight cancellation, and safe drains.
- [ ] Kill switch has access paths and enforcement suited for control-plane failures.
- [ ] Workers acknowledge stops; stale workers cannot continue mutations.
- [ ] `STOPPED` state persists across scheduler/worker restarts.
- [ ] Resumption has clear authority, revalidation, and criteria.
- [ ] Dashboards/alerts track executions, mutations, retries, and stop latency.
- [ ] Runbooks include stop, containment, verification, and recovery steps.
- [ ] Failure modes have been rehearsed with stored evidence.

If an automation can cause data loss or broad impact without a tested way to stop it, that is a readiness gap requiring resolution before production approval—or an explicit, properly authorized exception with clear limits.

## 18. Common Mistakes

- **Only disabling the scheduler:** enqueued jobs or active workers continue running. Stop admission, queues, and in-flight work per semantics.
- **Treating stop requests as completed stops:** workers may disconnect or ignore signals. Require acknowledgments and verify side effects.
- **Using broad admin permissions:** one bug can affect the entire account/cluster. Restrict scope and permissions.
- **Not capping concurrency:** multiple workers jointly overload dependencies. Calculate totals across instances and enforce caps.
- **Infinite retries:** amplify errors and generate duplicate side effects. Use max attempts, backoff, jitter, and idempotency.
- **Skipping input freshness checks:** remediation acts on stale metrics or spoofed events. Validate sources, timestamps, and schemas.
- **Killing processes mid-transaction:** leaves partial/corrupted data. Define checkpoints, safe drains, and reconciliation.
- **Auto-resuming after restarts:** automation restarts before the incident ends. Persist `STOPPED` and require resume approval.
- **Kill switch depending on the failing control plane:** unable to stop when needed. Design emergency paths and lease/fail-safe behaviors.
- **Not measuring stop latency:** unknown how long containment takes. Record request, acknowledgment, and final verification timestamps.
- **Not auditing activators:** impossible to trace decisions. Store actor, reason, scope, timestamps, and incident ID.
- **Testing only the stop button:** skipping queues, workers, stale processes, and external side effects. Rehearse end-to-end.
- **Skipping post-stop reconciliation:** payments, webhooks, or data mutations may be partially complete. Check idempotency and reconcile.
- **Not separating stop and resume authority:** emergency stops are hindered or automation auto-resumes. Define distinct authorities.
- **Detaching automation from SLOs:** jobs finish technically while hurting users. Track service impact and guardrails.

Assessing automation risk and emergency stop capabilities helps organizations bound fault impact, prevent automation from amplifying incidents, and recover under control. When every automation has an inventory, owner, least privilege, guardrails, stop semantics, audits, and recovery paths, operations teams can prove not only that tasks run, but that they stay in control when conditions turn abnormal. Evidence from testing kill switches from trigger through worker and verifying post-stop cessation is vital for ORR to clear automation for production operations.
