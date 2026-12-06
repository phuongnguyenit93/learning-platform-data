# Defining Conditions to Pause, Cancel, or Roll Back the Plan

A go-live plan must describe both how to bring a service into production and how to stop when real-world conditions become unsafe. A deployment can fail after traffic has shifted, data has been written under a new schema, or a dependency begins overloading. If a team prepares only the deployment schedule and success checks, they may not know when to halt rollout, when to cancel the remainder of the plan, or when to roll back versus forward-fix.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, go-live is a controlled operational activity tied to readiness, ownership, SLIs/SLOs, capacity, alerting, runbooks, incident response, and continuity. This lesson covers how to define triggers and thresholds before deployment, distinguish pause/cancel/rollback/forward-fix, assess reversibility of changes, assign decision authority, coordinate stop and recovery steps, communicate with stakeholders, and record evidence proving the plan stays controllable. The goal is enabling the team to recognize unsafe conditions early enough and take actions suited to the actual state of the service and data.

## 1. Why Must a Go-Live Plan Have Stop Conditions?

Go-live spans a period where multiple components change together: application versions, configurations, database schemas, traffic routing, feature flags, background workers, credentials, network rules, and dependency behaviors. An individual step can succeed on its own while the overall system misses its goal once components interact.

Stop conditions help teams:

- Prevent rollout expansion when signals indicate rising errors or risk.
- Limit blast radius by halting at the current wave or scope.
- Avoid continuing to write data in an inconsistent state.
- Protect users when critical journeys, security controls, or capacity fail.
- Choose the right action: hold and investigate, cancel undeployed portions, roll back, or fix forward.
- Clarify decision authority and execution responsibility.
- Maintain an auditable timeline for incident/change reviews and ORR.

A solid plan defines stop conditions before release schedule pressure sets in. Waiting until production fails to agree on thresholds and authority leads to prolonged debate while impact keeps spreading.

### 1.1. Four Questions That Must Have Answers

1. Which signals show the plan no longer meets safety conditions?
2. Who has authority to call a pause, cancel, or rollback, and who can act immediately to protect the service?
3. What is the safest action given the current state of traffic, transactions, schemas, and data?
4. What must be verified before resuming, closing, or confirming recovery?

### 1.2. A Deployment Plan Is a Bounded Decision

Go-live approval applies strictly to the reviewed release, scope, timing, conditions, and assumptions. If versions, traffic scope, dependencies, maintenance windows, owners, or risks shift materially, the decision may require re-review. Never treat an old approval as an open-ended license for future attempts.

## 2. Distinguishing Pause, Cancel, Rollback, and Forward-Fix

These terms describe distinct actions and must be used consistently across change records, runbooks, and incident communications.

| Action | When to Use | Expected Outcome | Resumption Criteria |
|---|---|---|---|
| **Pause / Hold** | Abnormal signals, missing evidence, or unclear conditions while the current state can be held safely. | Halt the next rollout step, maintain current scope, and investigate. | Signals stabilize, root cause is understood, and authority approves resuming. |
| **Cancel / Abort plan** | Plan has not started or has not reached an irreversible step; preconditions fail, window expires, or approval is revoked. | Do not continue the approved plan; move to a new schedule/plan or close the release attempt. | Requires a new plan or fresh approval per policy. |
| **Rollback** | Changes were applied and a verified path back to the prior state exists that is safe for data and side effects. | Restore prior version/config/traffic or state within defined scope. | Verification shows service and data meet recovery criteria. |
| **Forward-fix** | Rollback is unsafe, unfeasible, or would lose data; a controlled forward fix exists. | Fix the issue on the current state and bring the service to stability. | Fix is tested, rolled out, and verified under change/incident controls. |
| **Stop traffic / Contain** | Need to block new requests or side effects to curb impact. | Limit or block risky traffic/operations. | Safe conditions exist to reopen or transition to recovery. |

Pause can be the first step before rollback, but does not automatically imply rollback. Cancel applies to stopping an uncontinued plan or release attempt; rollback acts on deployed changes. Forward-fix is a recovery option when reverting to the old state is no longer safe.

### 2.1. Pause Is Not an Indefinite State

When pausing, record:

- Timestamp and reason for stopping.
- Current state of waves, tenants, regions, features, or components.
- Whether traffic and background processing continue.
- Who owns the investigation.
- Next review timestamp.
- Criteria to resume, cancel, or roll back.
- Maximum duration for hold status if policy specifies one.

If it is unknown whether the service can safely keep serving traffic, apply proper containment rather than merely halting the deployment pipeline.

### 2.2. Canceling Does Not Erase Partial Deployment Responsibilities

A plan can be canceled after some preparation or change steps have executed. You must document what changed, required cleanup, remaining resources, and whether the service needs separate rollback/forward-fix. Canceling a deployment schedule does not automatically undo side effects that already occurred.

## 3. Building a Go-Live State Model

The plan should describe deployment states so teams know what stage they are in and state transition rules. A state model prevents one team from thinking rollout stopped while another keeps shifting traffic or running migrations.

```mermaid
stateDiagram-v2
    [*] --> Planned
    Planned --> Ready: Preconditions and approvals pass
    Planned --> Cancelled: Window/approval/precondition invalid
    Ready --> Deploying: Authorized start
    Deploying --> Paused: Stop trigger or uncertainty
    Deploying --> Validating: Deployment steps complete
    Validating --> Paused: Validation inconclusive or threshold breached
    Validating --> Monitoring: Success criteria pass
    Paused --> Deploying: Resume approved
    Paused --> Cancelled: Plan withdrawn before irreversible change
    Paused --> RollingBack: Rollback selected and safe
    Paused --> ForwardFix: Rollback unsafe or unavailable
    Monitoring --> Completed: Observation window passes
    Monitoring --> Paused: Guardrail breached
    Monitoring --> RollingBack: Rollback decision
    Monitoring --> ForwardFix: Forward recovery decision
    RollingBack --> RecoveryValidation
    ForwardFix --> RecoveryValidation
    RecoveryValidation --> Completed: Recovery criteria pass
    RecoveryValidation --> Incident: Recovery not verified
    Cancelled --> [*]
    Completed --> [*]
    Incident --> [*]
```

State names may vary across organizations. What matters is defining transitions, owners, evidence, and permitted actions at each state.

### 3.1. States Must Stay Synchronized

The go-live coordinator needs a shared status source across the deployment pipeline, change record, incident channel, and operations dashboard. Every state transition requires a timestamp, decision maker, scope, and reference. Avoid posting status updates in chat without recording them in the change management system.

### 3.2. A Plan May Hold Multiple Component States

The application may be deployed while traffic has not shifted; database migration may be finished while workers stay off; one region may serve traffic while another has not started. Never report a generic "50% complete" if it obscures per-component status. Track separately:

- Deployed artifact/version.
- Configuration/feature flags.
- Database/schema/data migrations.
- Traffic routing and tenant/region scope.
- Workers, schedulers, queues, and integrations.
- Credential/certificate/network changes.

## 4. Defining Preconditions Before Starting

Pausing/canceling is easier when the team defines what must be true before go-live. Preconditions help catch an invalid plan before causing side effects.

### 4.1. Release and Change Preconditions

- Artifacts, checksums, versions, and configurations are identified.
- Change approvals are valid and match scope.
- Release window, timezone, and duration are confirmed.
- No conflicts with maintenance, freezes, or business-critical events.
- Migration order and dependency sequence are verified.
- Rollback/forward-fix plans fit the actual changes.
- Stop authority, operators, and backup contacts are ready.

### 4.2. Service Readiness Preconditions

- Service owner, technical owner, and on-call rotations confirm coverage.
- Critical SLIs/SLOs, dashboards, and alert routes are active.
- Runbooks and escalation paths are accessible.
- Capacity and dependencies are sufficiently stable.
- Backup/recovery points and restore evidence fit the changes.
- Security findings and access controls meet release gates.
- Synthetic journeys and smoke tests have baselines.

### 4.3. People and Coordination Preconditions

- Incident commander or go-live lead is assigned.
- Authorities for pause/cancel/rollback are present or reachable.
- Vendor/provider support is reachable if dependencies are involved.
- Support/customer communications are ready.
- Scribe for timeline, decisions, and evidence is assigned.
- Shift handovers and coverage end times are accounted for.

### 4.4. Precondition Invalidation

Preconditions become invalid when:

- Release artifacts or configurations change.
- Approvals or maintenance windows expire.
- A dependency suffers an incident or posts a maintenance notice.
- Capacity/SLIs/SLOs degrade relative to baseline.
- On-call or decision owners become unavailable.
- Latest backup/recovery point fails policy.
- New security advisories or change freezes take effect.

When a critical precondition fails, stop before the next step and re-evaluate. Never assume old approvals still apply.

## 5. Defining Pause Triggers and Thresholds

A trigger is an event or signal requiring the team to evaluate or halt the next step. A threshold is a specific pre-defined limit. Triggers can be qualitative conditions, provided verification methods and accountable owners are specified.

### 5.1. Common Trigger Categories

| Category | Example Trigger | Initial Action |
|---|---|---|
| User impact | Critical journey errors spike or transactions fail. | Pause traffic expansion, verify impact. |
| SLI/SLO | Availability/latency/errors breach rollout guardrails. | Hold current wave, inspect dashboards and samples. |
| Capacity | CPU, memory, connections, queues, or saturation hit limits. | Halt load increases, protect capacity and dependencies. |
| Data integrity | Mismatches, duplicates, missing records, or abnormal migration lag. | Halt related writes/replays, preserve evidence. |
| Security | Unauthorized access, secret exposure, or security control failure. | Contain, pause release, invoke security incident process. |
| Dependency | Provider outage, rate limits, or network failures. | Halt dependent rollout, consider degraded mode. |
| Deployment | Health check failures, crash loops, or version mismatches. | Halt next steps and isolate scope. |
| Observability | Lost telemetry/alerts prevent state assessment. | Never expand rollout without critical signals. |
| Change control | Expired approval, scope mismatch, or change conflict. | Hold until re-reviewed/re-approved. |
| People/coordination | Missing on-call or decision authority. | Hold before executing the next risky step. |

### 5.2. Defining Contextual Thresholds

For each threshold, record:

- Exact metric or event.
- Data source, query/alert version, and owner.
- Aggregation, percentiles, and observation window.
- Baseline and target/guardrail.
- Minimum sample size and handling of missing data.
- Scope by region, tenant, route, or transaction type.
- Automatic trigger vs. human confirmation.
- Action when breached.

"High latency" is insufficient. Specify latency percentile, endpoint/critical journey, measurement window, baseline, and rollout limit. Derive numbers from the service's SLOs, load tests, business requirements, or policies; never copy another service's thresholds.

### 5.3. SLI/SLO and Error Budget Thresholds

In progressive rollouts, burn rate or SLI degradation can govern wave expansion. Agree on:

- Which SLIs protect critical journeys.
- Short windows to catch regressions and long windows to evaluate trends.
- Sufficient sample requirements.
- Error budget policy and stop thresholds.
- Signals requiring immediate pause even before the observation window finishes.

Never use a global availability dashboard to ignore errors concentrated in one tenant, region, or transaction class. Analyze at the exact rollout scope.

### 5.4. When Telemetry Is Missing or Unreliable

Missing telemetry is not proof of system health. If key metrics, alert routes, or synthetic probes fail, the team cannot verify safety criteria. Pause rollout expansion, restore observability, or use a pre-approved alternative verification method.

## 6. Defining Plan Cancellation Triggers

Canceling generally fits prior to start or when the plan can no longer satisfy execution requirements. Canceling is not a substitute for rollback if changes already caused production side effects.

### 6.1. Scenarios Warranting Cancellation

- Approval is revoked or expired.
- Artifacts/configuration mismatch the reviewed versions.
- Vendor changes the maintenance window or insufficient time remains.
- Change conflicts with freezes, incidents, or business events.
- Critical dependencies/preconditions fail without alternatives.
- Decision authorities or on-call coverage are unavailable.
- New tests uncover flaws invalidating the plan.
- Major scope/architecture shifts render old risk assessments invalid.
- New security/legal/compliance restrictions arise.
- Recovery paths or monitoring cannot be assured during deployment.

### 6.2. Canceling Before vs. After Side Effects

Before side effects: stop pipelines, release reservations if safe, notify stakeholders, and create a new plan once conditions pass.

After side effects: inventory completed steps, data/config/traffic states, temporary resources, and pending transactions. Decide cleanup, rollback, or forward-fix separately. Never mark a release "cancelled" and leave the system in a partial state.

### 6.3. Cancellation and Rescheduling

When rescheduling, re-verify:

- Approvals and change references.
- Artifacts, configs, and migration scripts.
- Dependency health, vendor windows, and capacity.
- Backup/recovery points.
- On-call coverage and support contacts.
- Baseline metrics and release readiness evidence.
- Validity windows of tests/approvals.

Never clone an old plan verbatim if assumptions have changed.

## 7. Deciding Rollback vs. Forward-Fix

Rollback is not always the safest path. A migration may have altered schemas incompatibly; transactions may have triggered external side effects; certificate or key rotations may have invalidated old credentials. Before rolling back, understand the exact current state and impact of reverting.

### 7.1. Pre-Rollback Questions

- Which changes were applied and across what scope?
- Can application/config/traffic return to the old version?
- Can the old version read the new data/schema?
- Have transactions, events, webhooks, or external side effects committed?
- Can migrations be reversed without data loss?
- Will rollback prolong the outage or cause split-brain?
- Are valid backups/checkpoints available and have restores been tested?
- Who approves and who executes each step?
- Which post-rollback validations prove service recovery?

### 7.2. When to Choose Forward-Fix

Forward-fix fits when:

- Schemas/data moved forward and old code is incompatible.
- Rollback would lose valid transactions or side effects.
- Old vendor endpoints/APIs were turned off.
- Migrations are irreversible but fixable via safe additive migrations.
- The fix is smaller and deployable under containment.
- Rollback poses greater risk than staying on the current state.

Forward-fix still requires change/incident controls, testing, canarying, stop criteria, and a recovery plan. Never call an unreviewed hotfix a controlled forward-fix.

### 7.3. When to Stop Traffic First

If continuing to serve requests risks worsening corruption, duplicates, or external side effects, you may need to disable features, switch to read-only mode, rate-limit, or block routes prior to rollback/forward-fix. Stopping traffic requires clear scope and communications; keep safe journeys running where possible.

### 7.4. Application Rollback Does Not Equal Data Rollback

Pay close attention here. An application can revert to an older version while the database schema, event formats, or data remain upgraded. Separate in the plan:

- Application artifact rollback.
- Configuration/feature flag rollback.
- Traffic/routing rollback.
- Database/schema/data migration recovery.
- Queue/event replay or compensation.
- External provider/partner state reconciliation.

Never issue a single blanket rollback command when components have differing reversibility.

## 8. Designing Reversible Changes

Rollback capability comes from pre-go-live design and rehearsals—not just a "rollback command" section in a runbook.

### 8.1. Expand-and-Contract for Schemas

Common strategy:

1. Expand: add schemas/fields compatible with both old and new code.
2. Deploy new code in waves, reading/writing per the compatibility contract.
3. Backfill or dual-read/dual-write per tested design.
4. Verify data and migrated consumers.
5. Contract: remove old fields/APIs in a later release once zero consumers remain.

Never drop or redefine fields in the same step if old code might run within the rollback window.

### 8.2. Feature Flags

Feature flags enable turning off new functions without redeploying. Define:

- Flag owner, default state, and scope.
- Can it change independently of artifacts?
- Does it affect data writes or side effects?
- Are there cross-region propagation delays?
- Are flag states audited and reversible?
- When off, does the system revert to safe behavior?
- Does the flag have an expiry and cleanup plan?

Disabling a flag does not automatically reverse written data or external actions already sent.

### 8.3. Canary and Progressive Delivery

Rolling out in waves limits blast radius. Each wave requires:

- Clear scope (traffic, tenants, regions, or instances).
- Success/stop thresholds.
- Observation window.
- Capacity and dependency headroom.
- Results verifier.
- How to halt and revert to the previous scope.

Never open the next wave solely because the deployment pipeline turned green; verify user journeys and operational signals.

### 8.4. Backups, Checkpoints, and Restores

If changes can impact data, document recovery points, backup IDs, encryption/key dependencies, restore methods, and RTO/RPO. Check restore evidence before risky changes. A newly created backup without restore verification does not prove recoverability.

### 8.5. External Side Effects

Payments, emails, SMS, webhooks, shipments, and partner APIs may be irreversible. Implement idempotency, deduplication, outbox patterns, compensation, and reconciliation. Record which side effects went out, provider references, and how final states are verified.

## 9. Defining Criteria to Resume Rollout

Resuming is not automatic the moment an alert clears. The team must prove conditions stabilized and root causes or uncertainties are sufficiently addressed.

### 9.1. Resume Criteria

- The pause trigger is explained or has an approved mitigation.
- SLIs/SLOs returned within resume thresholds across the defined observation window.
- Capacity and dependencies retain headroom for the next wave.
- Data integrity and transaction states are verified.
- Deployment artifacts/configs match the plan.
- Monitoring/alerts and on-call coverage are active.
- Side effects, queues, and background jobs are in known states.
- The decision owner approves resuming per the authority matrix.
- Plans and stakeholder updates reflect any modifications.

### 9.2. Resuming from Checkpoints

Record the last completed step, next step, altered resources, and operations that must not re-run. Idempotent workflows can resume by run ID; non-idempotent mutations must query state first.

### 9.3. Never Resume When Cause Is Unknown

If errors vanish without explanation, continue observing or run bounded tests. Never expand traffic when a critical failure mode lacks an explanation, containment, or risk decision.

## 10. Decision Authority and Responsibilities

The go-live plan must define who can request a stop and who makes official decisions. In emergencies, operators/on-call may need authority to pause or contain immediately to limit impact; resuming, major rollbacks, or risk acceptance require appropriate authority.

| Role | Responsibilities |
|---|---|
| Go-live lead/coordinator | Track timeline, checklists, states, and coordinate teams. |
| Incident commander | Coordinate incidents when impact occurs; align priorities, comms, and recovery. |
| Service owner | Accountable for service readiness and impact. |
| Release/deployment owner | Manage artifacts, pipelines, rollouts, and deployment checkpoints. |
| Operations/on-call | Monitor signals, propose/invoke pause authority, and run authorized runbooks. |
| Data owner | Assess schemas, data integrity, restores, and reconciliation. |
| Security owner | Assess security triggers, containment, and access. |
| Business owner | Assess user/business impact and accept impact within authority. |
| Change authority | Approve changes, emergency changes, cancel/reschedule, or rollback per policy. |
| Communications/support lead | Update stakeholders, customer support, and status messages. |

### 10.1. Stop Authority

The plan must specify who can call an immediate pause upon spotting danger. If an operator holds stop-the-line authority per policy, they need not wait for a full meeting to halt a hazardous action. Post-containment, decision authorities review state and select next steps.

### 10.2. Decision Authority

Specify who decides:

- Resuming rollout.
- Canceling or rescheduling.
- Rolling back application/config/traffic.
- Changing schema/data recovery plans.
- Switching to forward-fix.
- Reopening traffic or features.
- Accepting residual risk or closing the incident.

Authority must align with impact type. For example, data restores may require the data owner; security containment requires security authority; business transaction changes may require the business owner.

### 10.3. Executors vs. Verifiers

For critical operations, separate executor and verifier when policy requires. The executor records command/runbook version, target scope, output references, and results. The verifier inspects actual system state—not just the executor's terminal output.

## 11. Pause and Triage Procedure During Go-Live

### Step 1: Halt Expansion

Stop the next wave, next traffic shift, or next feature enablement. Confirm pipelines/schedulers will not advance automatically.

### Step 2: Protect Current State

If needed, disable features, rate-limit, enable read-only mode, or isolate routes to prevent further impact. Avoid new actions that alter data while state is unclear.

### Step 3: Establish Scope

Record affected release versions, regions, tenants, traffic percentages, components, transactions, and dependencies. Compare against pre-go-live baselines.

### Step 4: Collect Evidence

Capture metrics, logs, traces, alerts, deployment events, config diffs, database migration states, queues, and external provider references. Log timestamps/timezones and correlation IDs.

### Step 5: Assess Impact and Recovery Options

Evaluate user impact, data integrity, security, capacity, and recoverability. Compare rollback, forward-fix, degraded mode, and holding.

### Step 6: Make a Decision

The incident commander/change authority alongside relevant owners records the decision, scope, rationale, risks, and executor.

### Step 7: Execute and Verify

Run the runbook by checkpoint, verify postconditions, and update status. If recovery fails, keep the incident open and escalate.

### Step 8: Communicate and Review

Broadcast status, impact, and next update. Post-event, update change records, decision logs, postmortems, and go-live plans.

## 12. What Must a Rollback Runbook Include?

A rollback runbook must describe sequence, preconditions, approved commands/automation, expected results, stop conditions, and validation. A single line reading "redeploy old build" is insufficient.

### 12.1. Required Inputs

- Service, release, environment, region, and scope.
- Rollback trigger and decision reference.
- Current version and target rollback version.
- Artifact checksums and configuration versions.
- Database/schema/data migration state.
- Traffic/feature flag/worker states.
- Backups/checkpoints and restore evidence.
- Dependency/vendor statuses.
- Owners, executors, verifiers, and escalation contacts.

### 12.2. Rollback Sequence

Order depends on architecture. Illustrative sequence:

1. Stop rollout and block further changes.
2. Contain traffic/features if necessary.
3. Confirm data/write/queue states and preserve evidence.
4. Confirm rollback targets and compatibility.
5. Revert application/config/traffic per runbook.
6. Recover or reconcile data strictly per separate tested plan.
7. Resume workers/consumers in a bounded manner after verification.
8. Run smoke/synthetic/critical journeys.
9. Monitor SLIs/SLOs, capacity, dependencies, and data integrity.
10. Record recovery results and decisions to reopen traffic.

Never apply this sequence blindly across all systems. Tailor it to the dependency graph and actual state.

### 12.3. Stop Conditions During Rollback

Halt rollback and escalate if:

- Target version is incompatible with current schema/data.
- Artifacts/checksums mismatch.
- Backups/checkpoints are invalid or inaccessible.
- Signs of split-brain or multiple writers appear.
- Unidentified external side effects exist.
- Rollback commands impact areas outside approved scope.
- Post-step verification fails expected results.

### 12.4. Rollback Validation

Verify:

- Version/config/traffic match target state.
- Critical journeys complete with proper business semantics.
- SLIs/SLOs sit within recovery thresholds.
- Data invariants, queues, and transactions reconcile.
- Security/access and certificates operate properly.
- Background workers do not create duplicates or mis-replay.
- Alerts and on-call receive signals normally.
- User/support communications reflect actual status.

## 13. Canceling the Plan and Handling Partial Deployment States

If canceling after partial deployment, build a state inventory so no resources or side effects are forgotten.

### 13.1. Partial Deployment Inventory

Record for each component:

- Before and after states.
- Applied versions/configs.
- Checkpoint reached by migrations.
- Percentage of traffic/tenants/regions shifted.
- Feature flag and worker states.
- Pending requests/transactions.
- Queued/emitted or unprocessed events.
- Credential/certificate/network changes.
- Required cleanup and owners.

### 13.2. Cleanup Decisions

Execute cleanup only when confident resources are unused and deletion is safe. Never delete databases, queues, secrets, or artifacts simply because a release was canceled. Certain resources must stay for investigation, reconciliation, or rollback.

### 13.3. Closing the Release Attempt

Record final state: `cancelled-before-change`, `cancelled-after-partial-deployment`, `rolled-back`, `forward-fixed`, or `deferred`. Link incidents/changes, evidence, findings, and next plans. Final state must be confirmed by the service owner/release authority.

## 14. Communications During Pause, Cancel, or Rollback

Messages must clearly state actions and impact. Never post a simple "deployment delayed" if traffic shifted and users are hitting errors.

### 14.1. Audiences

| Audience | Information Needed |
|---|---|
| Release team | Pipeline status, stop step, owners, and checkpoints. |
| Operations/on-call | Impact, alerts, runbooks, scope, and escalation. |
| Business owner | User impact, restricted functions, and needed decisions. |
| Customer support | User messaging, lookup instructions, and actions not to request. |
| End users/customers | Service status, impact, safe workarounds, and next update. |
| Security/data teams | Evidence, access/data impact, and required containment. |
| Vendors/partners | Case references, dependency symptoms, scope, and coordination requests. |

### 14.2. Pause Notification Template

```text
Release/change: <reference>
Service/environment: <scope>
Status: PAUSED / HOLD
Time: <timestamp and timezone>

Reason:
- <trigger and evidence>

Current state:
- <deployed version, traffic scope, data/worker state>

Immediate action:
- <stop next wave / contain / observe>

Decision owner:
- <role/team>

Next review:
- <time and channel>
```

### 14.3. Rollback/Cancel Notification Template

```text
Release/change: <reference>
Service/environment: <scope>
Status: ROLLBACK IN PROGRESS / CANCELLED
Time: <timestamp and timezone>

Decision:
- <rollback/cancel/forward-fix and authority>

Scope and user impact:
- <affected region, tenant, feature or journey>

Recovery action:
- <runbook/checkpoint reference>

Validation:
- <tests and signals being checked>

Next update:
- <time and channel>
```

Never place secrets, tokens, personal data, or exploit details in broad announcements. Use access-controlled incident channels for sensitive info.

## 15. Post-Rollback or Post-Cancellation Monitoring

Finishing a rollback command does not mean the service has recovered. Maintain an observation window and recovery criteria matching incident recovery.

### 15.1. Heightened Monitoring

Monitor:

- Critical SLIs/SLOs, error rates, and latency.
- Traffic distribution and region/tenant health.
- Database connections, replication lag, and data invariants.
- Queue depth, oldest age, DLQ, and consumer lag.
- Payment/external side effects and reconciliation.
- CPU/memory/storage/network saturation.
- Alert delivery and on-call acknowledgement.
- Security events, access, and secret/certificate states.

### 15.2. Reopen Triggers

Define criteria to reopen the incident or trigger further action if:

- SLIs continue degrading post-rollback.
- Data mismatches or duplicates surface later.
- Backlogs fail to drain at expected rates.
- Dependencies/providers continue failing.
- Returning traffic induces saturation.
- Unresolved side effects or security events remain.

### 15.3. Post-Event Review

Record actual timelines, triggers, decisions, actions, recovery time, user impact, and plan deviations. Update thresholds, runbooks, tests, dependency maps, and release strategies if gaps emerged. Retain evidence and decision histories per retention policies.

## 16. End-to-End Example: Canary Release of Order API

Assume Order API releases a new version at 5% canary traffic in one region. The release includes application changes, an expand database migration, and enabling new consumers post-validation.

### 16.1. Pause Trigger

After canary receives traffic, p95 latency for `create-order` breaches the defined guardrail while retry rates to a dependency spike. The overall dashboard still shows healthy availability, but per-endpoint breakdown reveals the critical `create-order` journey is impacted.

The go-live lead halts traffic expansion. The deployment pipeline pauses; new consumer concurrency is not increased. Operations inspects metrics, samples, and request traces. The incident commander evaluates rate-limiting or disabling the new feature to reduce impact.

### 16.2. Rollback Assessment

The old application version stays compatible with the expanded schema because the migration used expand-and-contract. No contract migration ran. The team verifies committed transactions and confirms no irreconcilable external side effects occurred.

Rolling back the application to the prior version is safe per rehearsal. The data owner confirms no schema reversal is needed; the new schema remains during the compatibility period.

### 16.3. Execution and Verification

Release authority decides to roll back application/traffic per runbook. Afterward, the team verifies versions, the `create-order` journey, SLIs/SLOs, queues, and data invariants. Heightened monitoring runs through the approved observation window.

### 16.4. Conclusion

The release attempt is recorded as `rolled_back`; the incident closes once recovery criteria pass. Findings on query plans and retry behavior receive owners, deadlines, and retests. The next go-live requires additional load tests and fresh approvals if changes invalidate prior evidence.

## 17. Sample Go-Live Stop-Control Record

```yaml
go_live_control:
  change_ref: CHG-ORDER-2026-041
  service: order-api
  release: "2026.12.1"
  environment: production
  scope:
    region: region-a
    rollout_strategy: canary
    initial_traffic_percent: 5
  authority:
    go_live_lead: release-coordinator
    stop_authority: operations-oncall
    decision_owner: production-change-authority
    data_approver: order-data-owner
  preconditions:
    readiness_review: approved
    artifact_verified: true
    backup_recovery_evidence: REC-EV-2026-19
    oncall_coverage: confirmed
  stop_triggers:
    - id: STOP-SLI-01
      signal: create_order_latency_p95
      threshold_ref: approved-order-slo-guardrail
      window: approved-observation-window
      action: pause_traffic_expansion
    - id: STOP-DATA-02
      signal: order_integrity_mismatch
      threshold_ref: zero_unexplained_mismatch
      action: contain_writes_and_escalate
    - id: STOP-OBS-03
      signal: critical_telemetry_unavailable
      threshold_ref: observability-readiness-policy
      action: hold_next_wave
  recovery:
    application_rollback: runbooks/order-api-rollback
    data_recovery: runbooks/order-data-recovery
    forward_fix_owner: order-api-owner
  review:
    next_checkpoint: after_each_rollout_wave
    evidence_store: controlled-change-evidence/CHG-ORDER-2026-041
```

This is a structural example. Traffic percentages, thresholds, windows, authorities, and recovery references must come from actual plans and policies. A `true` value in YAML is merely configuration data; ORR requires links to evidence proving preconditions were met.

## 18. Sample Pause/Rollback Decision Record

```yaml
go_live_decision:
  id: GL-DEC-2026-018
  change_ref: CHG-ORDER-2026-041
  decided_at: "2026-12-01T10:45:00Z"
  current_state: canary_5_percent
  trigger:
    id: STOP-SLI-01
    evidence_ref: dashboards/order-api-canary?from=10:30&to=10:45
    observed_condition: latency_guardrail_breached
  action: rollback_application
  rationale: previous_application_version_is_schema_compatible
  authority:
    decision_owner: production-change-authority
    data_owner_review: approved
  scope:
    regions: [region-a]
    traffic: canary
  execution:
    runbook: runbooks/order-api-rollback
    executor: release-operations
    verifier: service-operations
  validation:
    critical_journey: pending
    data_integrity: pending
    slo_observation: pending
  status: in_progress
```

This template illustrates a decision record, not live operational data. Evidence references must be valid repository links/IDs; never use fake URLs or values as production evidence.

## 19. Evidence Required in the ORR Package

| Category | Evidence | What Reviewers Must Verify |
|---|---|---|
| Go-live scope | Release, artifact, environment, region, tenant, and rollout strategy. | The plan matches the exact approved scope. |
| Preconditions | Checklists, approvals, owner/on-call, dependencies, and recovery evidence. | Start conditions remain valid. |
| Stop triggers | Metrics/events, thresholds, windows, sources, and actions. | Triggers are measurable and lead to clear actions. |
| Authority | Stop authority, decision owner, executor, and verifier. | Empowered and accountable roles are assigned. |
| Pause/cancel | State transitions, timestamps, reasons, and notifications. | Ability to halt and synchronize state. |
| Rollback/forward-fix | Runbooks, compatibility, checkpoints, rehearsals, and approvals. | Recovery options are viable with real data. |
| Data/side effects | Migration state, idempotency, queues, transactions, and reconciliation. | Stopping or reverting causes no data loss or duplication. |
| Communications | Stakeholder/customer messages and update cadence. | Affected parties receive accurate updates. |
| Recovery validation | Smoke/synthetics, SLIs/SLOs, integrity, and heightened monitoring. | The service truly recovers post-action. |
| Decision history | Decision records, change/incident references, and approvers. | Conclusions are fully traceable. |
| Lessons/actions | Findings, owners, due dates, and retests. | Gaps are tracked and closed post-event. |

Evidence must carry timestamps/timezones, scope, versions, sources, actors, and reviewers. Never save only rollback commands; include rehearsal results and post-execution verification.

## 20. Acceptance Criteria for the Pause/Cancel/Rollback Plan

| ID | Acceptance Criterion | Evidence |
|---|---|---|
| GLP-SCOPE-01 | Release scope, version, environment, and rollout waves are defined. | Go-live plan/change record. |
| GLP-PRE-02 | Preconditions and expiry/revalidation triggers are documented. | Readiness checklist and approval. |
| GLP-STOP-03 | Stop triggers define metrics/events, thresholds, windows, and actions. | Guardrail config and alert/test evidence. |
| GLP-AUTH-04 | Stop authority, decision owner, executor, and verifier are designated. | Authority/RACI record. |
| GLP-STATE-05 | Pause/cancel/rollback/forward-fix have clear state transitions. | State model and runbook. |
| GLP-CANCEL-06 | Cancellation addresses partial deployment states and cleanup. | Partial deployment inventory. |
| GLP-ROLL-07 | Rollback includes compatibility, checkpoints, and data recovery assessment. | Rollback rehearsal and migration plan. |
| GLP-DATA-08 | Transactions, queues, and external side effects have reconciliation. | Data validation/idempotency evidence. |
| GLP-RESUME-09 | Resume criteria and checkpoints are defined. | Resume checklist/test. |
| GLP-COMMS-10 | Pause/cancel/rollback communications define audiences and cadence. | Message templates and exercise records. |
| GLP-VERIFY-11 | Recovery validation covers critical journeys, SLIs/SLOs, and integrity checks. | Recovery test/monitoring evidence. |
| GLP-ORR-12 | ORR package retains decisions, owners, evidence, and follow-ups. | Evidence register and decision log. |

Thresholds, observation windows, and recovery targets must follow approved SLOs, RTO/RPO, traffic profiles, and policies. Never treat illustrative numbers here as default configurations.

## 21. Common Mistakes

**Having rollback commands without triggers.** The team does not know when to stop. Define triggers/thresholds before go-live.

**Stopping the pipeline while letting traffic expand.** Halting the deploy job fails to protect user journeys if routing/workers continue mutating. Check all rollout controls.

**Confusing pause with rollback.** Reverting prematurely can add risk. Assess state, impact, and recovery options first.

**Canceling after partial deployment without an inventory.** In-flight resources and transactions get left behind. Record per-component states.

**Rolling back application and database together.** Old versions may fail against new schemas. Separate app, config, traffic, and data recovery.

**Assuming flag-off reverses all side effects.** Written data or sent webhooks still persist. Use reconciliation/compensation.

**Resuming the moment an alert clears.** The underlying cause may persist. Require an observation window and resume criteria.

**Thresholds lacking scope or sample size.** Aggregate metrics can mask failures in one tenant. Analyze by critical journey and rollout scope.

**Lacking stop authority.** Teams debate while impact grows. Grant stop-the-line authority per policy and review post-containment.

**Failing to communicate status.** Support and users receive wrong info. Use templates tailored to pause/cancel/rollback.

**Closing the change as soon as the rollback command finishes.** Data or backlogs may still be unrecovered. Close only after recovery validation.

**Skipping plan revalidation upon rescheduling.** Dependencies, approvals, or evidence have shifted. Re-verify preconditions and scope.

## 22. Pre-Approval Checklist for the Go-Live Plan

- [ ] Release scope, artifacts, configuration, environment, regions, and rollout waves defined.
- [ ] Preconditions have owners, evidence, and validity windows.
- [ ] Stop triggers and thresholds bind to critical SLIs/SLOs, data, and security.
- [ ] Metric sources, windows, samples, and scopes are documented.
- [ ] Pause, cancel, rollback, and forward-fix are clearly distinguished.
- [ ] Stop authority, decision owner, executor, and verifier are designated.
- [ ] Pipelines, traffic, workers, and feature flags have synchronized stop controls.
- [ ] Partial deployment inventory and cleanup procedures are ready.
- [ ] Rollback compatibility with schemas/data has been assessed.
- [ ] Backups/checkpoints and restore evidence match the changes.
- [ ] External side effects, queues, transactions, and reconciliation are controlled.
- [ ] Forward-fix paths have owners, tests, approvals, and stop conditions.
- [ ] Resume criteria, observation windows, and checkpoints are defined.
- [ ] Communication templates for pause/cancel/rollback are prepared.
- [ ] Runbooks are rehearsed with executors and verifiers.
- [ ] Recovery validation covers critical journeys, SLIs/SLOs, and data integrity.
- [ ] Evidence repository logs decisions, timestamps, scope, actors, and reviewers.
- [ ] Revalidation triggers on reschedule or assumption shifts are defined.
- [ ] Follow-up actions, postmortems, and owners are prepared.

A go-live plan is ready when the team knows which conditions require stopping, who can call a stop, the live state of every component, and which actions are safe for data and existing side effects. Pause holds rollout in an investigable state; cancel terminates an invalid plan; rollback applies only when the reverse path is proven safe; forward-fix is controlled as a new change. When triggers, authority, runbooks, communications, and recovery evidence are prepared upfront, teams can contain impact and make transparent decisions throughout go-live.
