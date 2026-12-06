# Preparing Contingency Plans for Unplanned Situations During Go-Live

Go-live plans are usually built around an expected sequence: teams finish pre-checks, deploy the release, shift data or traffic, validate business journeys, and hand over to operations. Reality can diverge from that sequence. Migrations overrun windows, reconciliation mismatches occur, certificates fail to load in a region, vendors go unresponsive, approvers are absent, or a change triggers unexpected failures outside planned scope. With only a primary timeline, teams risk pressing forward after safety conditions have shifted.

A contingency plan pre-defines how to detect, evaluate, decide, and handle deviations that could disrupt cutover or impact post-go-live service. It must answer: what triggers action, who holds authority to stop or redirect, which data states need protection, which recovery options remain viable, who needs notifying, and which criteria permit resuming the main plan.

Within `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, contingency planning connects readiness evidence to live orchestration when reality diverges from expectations. Plans must ground in defined dependencies, RTO/RPO, SLIs/SLOs, runbooks, ownership, vendor support, and risk acceptances. They must be concrete enough for on-call staff to execute under time pressure while retaining control, evidence, and data integrity.

## 1. Distinguishing Contingency, Workaround, Fallback, Abort, and Rollback

These terms relate yet solve distinct scenarios.

| Concept | Purpose | Example |
|---|---|---|
| Contingency plan | Plan for handling an identified unexpected scenario | If migration misses checkpoint before deadline, hold write freeze and switch to data recovery branch |
| Workaround | Temporary method to preserve partial functionality | Temporarily process a batch of transactions manually during an integration outage |
| Fallback | Switching to an alternative method or component | Route traffic to a pre-verified backup provider |
| Abort | Stopping cutover before completion while keeping the system in a defined safe state | Do not shift traffic when reconciliation fails |
| Rollback | Reverting to a prior state/version/config via procedure | Switch routing back to legacy app when new version fails and data stays compatible |
| Recovery | Restoring service or data after disruption | Restore backups, replay events, and verify business state |
| Degraded operation | Maintaining core functions at reduced capacity or features | Disable secondary reports while continuing order intake |
| Escalation | Referring an issue to a role with higher authority or expertise | Page incident commander, service owner, or vendor emergency support |

A contingency plan is the overarching structure; branches within it may invoke workarounds, fallbacks, aborts, rollbacks, or recovery. Never assume rollback is always viable. Once the new system accepts writes, reverting to the old version can lose or corrupt data if schemas and write paths are incompatible.

## 2. Defining Response Objectives and Principles

The top objective is protecting people, data, and services; next comes preserving critical functions, restoring control, and deciding whether to continue go-live.

Principles:

- **Protect state:** know the exact state of data, traffic, queues, transactions, and configs before acting further.
- **Stop at the right moment:** never proceed with side-effecting steps once preconditions or gates fail.
- **Clear decision authority:** coordinators, technical leads, and risk-acceptance authorities hold distinct roles.
- **Act via runbooks:** prefer tested procedures with explicit bounds.
- **Preserve evidence:** log timestamps, states, decisions, executors, and outcomes.
- **Contain blast radius:** isolate affected tenants, regions, features, or traffic cohorts.
- **Communicate consistently:** maintain a single status source and single communications lead.
- **Verify before reopening:** never treat healthy processes as proof that business flows recovered.
- **Never hide uncertainty:** if commit state is unknown, hold `unknown` and reconcile.
- **Learn from deviations:** update risk registers, runbooks, timelines, and readiness criteria post-event.

## 3. Analyzing What Could Diverge from the Plan

Start by walking each cutover phase and asking what could invalidate preconditions, actions, or outcomes.

### Scenario Categories

| Category | Unplanned Situation | Potential Impact |
|---|---|---|
| Schedule/timing | Task overruns, late approval, maintenance window closes | Insufficient time left to verify or roll back |
| Infrastructure | Cluster, node, storage, or load balancer unavailable | Deployment/migration blocked or capacity lost |
| Network/connectivity | DNS, TLS, firewall, route, or private endpoint fails | Service cannot reach dependencies |
| Data | Invalid backup, migration mismatch, high replication lag | Integrity loss or RPO breach |
| Application | Startup failure, regression, crash loop, or schema incompatibility | Traffic cannot be served safely |
| Capacity | CPU, memory, connections, quotas, or queues breach limits | Widespread degradation upon load shift |
| Security/access | Wrong credentials, missing rights, leaked secrets, or policy block | Unable to act or security incident triggered |
| Vendor/partner | Provider outage, unresponsive support, quota throttled | Critical dependency unavailable |
| People | Missing owner, unreachable approver, lacking SME | Decisions or execution stall |
| Process | Gate lacks evidence, freeze conflict, wrong version | Out-of-order execution or scope violation |
| Users/business | Abnormal traffic, transaction spikes, undelivered notices | Business impact and rising support volume |
| External | Regional outage, power loss, weather, regulatory, or partner event | Cutover window becomes unsafe |

Do not write separate scripts for every minor glitch. Group scenarios sharing triggers, impacts, and treatments; keep scenarios separate whenever consequences or recovery branches differ.

## 4. Identifying Critical Scenarios by Risk and Dependency

Prioritize scenarios likely to lose control, harm data, or render the service inoperable.

Questions:

- What could disable core capabilities?
- What could lose, duplicate, or corrupt data?
- Which dependencies are single points of failure?
- Which steps carry hard-to-reverse side effects?
- At what point does rollback cease being safe?
- What could blind on-call or block them from acting?
- Which vendors or approvers sit on the critical path?
- If the cutover window ends, what state is the system left in?
- How long can we safely operate in a mixed state?
- Which events mandate escalating to incident management?

### Priority Classification

- **Critical scenario:** risks severe data loss, compromise, widespread outage, or loss of recoverability.
- **High scenario:** risks breaking vital capabilities, breaching RTO/RPO, or forcing cutover abort.
- **Medium scenario:** causes slowness or degradation with tested workarounds.
- **Low scenario:** minor impact manageable under routine operations.

Severity and likelihood must follow organizational risk taxonomies. Rare yet irreversible events still demand mandatory contingency plans.

## 5. Writing Triggerable Scenarios

A scenario named "database issue" is too vague to coordinate. Each scenario needs conditions, signals, and scope.

A strong description includes:

- **Scenario ID and name:** stable identifier.
- **Phase:** pre-cutover, during migration, traffic shifting, or hypercare.
- **Trigger:** observable condition initiating the response branch.
- **Scope:** service, component, tenant, region, or workflow.
- **Expected state:** safe state to maintain.
- **Immediate action:** first step.
- **Decision owner:** role empowered to select the branch.
- **Playbook:** operational runbook.
- **Exit criteria:** conditions to conclude the branch.
- **Evidence:** logs, metrics, audits, or decision records.
- **Communication:** audiences and update cadence.

Example:

"During data sync, replication lag exceeds 90 seconds continuously for 5 minutes and fails to drop across two checkpoints. Data Lead notifies Cutover Lead, holds write traffic per defined mechanism, refrains from shifting traffic to target, logs replication position, and pages DBA. Decision authority chooses to wait within buffer, reduce scope, or abort. Open the gate only once lag returns below threshold and reconciliation passes."

Triggers must be measurable or verifiable. Avoid vague terms like "too long" or "many errors" without thresholds or interpretive authority.

## 6. Defining Triggers, Thresholds, and Stop Conditions

Triggers initiate response branches; stop conditions halt execution when risks breach bounds. Define both upfront.

Example triggers:

- Migration misses checkpoint by deadline.
- Error rate breaches threshold over observation window.
- SLI burn rate exceeds guardrail.
- Replication lag or queue age exceeds limit.
- Data reconciliation detects mismatches.
- Unable to verify backups or restore points.
- Vendor fails to confirm support by required milestone.
- Both primary and backup approvers unavailable.
- Security alerts or credential exposures arise.
- Insufficient time left for rollback and verification in window.

### Thresholds Must Carry Context

Record metric, window, sample size, scope, telemetry source, and verifier for each threshold. For example, a 5% error rate on 20 requests differs completely from 5% on 100,000 requests. At low traffic, pair with synthetic tests and business validation.

### Overall Stop Conditions

Halt side-effecting operations when:

- Data or transaction state is unknown.
- Evidence for a critical gate becomes invalid.
- Blast radius exceeds approved scope.
- Risk of data loss or broken consistency emerges.
- A security incident requires investigation.
- No authorized decision maker is available.
- Rollback path is lost or lacks execution time.
- System breaches SLI, capacity, or dependency stop thresholds.
- Tests/automation hit the wrong target.

Stopping does not mean shutting down the entire system. Hold a safe state, contain impact, and enter the right branch.

## 7. Defining Decision Authority During Incidents

In surprises, everyone must know who can stop tasks, who chooses technical paths, who approves risks, and who communicates.

| Role | Authority/Responsibilities |
|---|---|
| Cutover Lead | Coordinates, halts progression on approved stop conditions, convenes gates, updates timeline |
| Incident Commander | Commands incidents upon escalation, delegates, manages priorities |
| Service Owner | Accountable for service outcomes, readiness, and proceed/hold recommendations |
| Technical Lead | Proposes and coordinates technical mitigations, rollbacks, failovers, or recovery |
| Data Lead | Evaluates data states, checkpoints, consistency, and reversibility |
| Security Lead | Directs security incident branches and containment per policy |
| Business Owner | Assesses business impact and feature priorities |
| Risk Approver | Accepts residual risks or exceptions within authority |
| Communications Lead | Publishes verified updates to proper audiences |
| Scribe | Logs timeline, decisions, owners, actions, and evidence |
| Vendor Coordinator | Liaises with providers, tracks cases, and escalates |

One person can cover multiple roles without blurring authority. The Cutover Lead can hold cutover on stop conditions; that does not grant them implicit authority to accept security or data risks.

### When Approvers Are Unreachable

Plans must name alternate approvers or hold rules. Never self-promote attendees' authority on the fly. Without valid authority for hard-to-reverse actions, hold a safe state and escalate per governance.

## 8. Distinguishing Contingency from Incident Management

A deviation may stay within cutover coordination or become a production incident. Define clear escalation triggers.

- **Cutover deviation:** controlled variance not yet impacting live service or staying within cutover bounds.
- **Operational incident:** production service disrupted/degraded or risking threshold breaches.
- **Security/privacy incident:** signs of compromise, data/credential exposure, or unauthorized access; invokes specialized process.
- **Data integrity incident:** data lost, corrupted, duplicated, or indeterminate; requires data owner and incident command.
- **Safety/business-critical event:** impacts transactions or obligations needing specialized escalation.

Upon moving to incident management, maintain links to the cutover record. The Incident Commander drives response; the Cutover Lead supports timelines and go-live state decisions. Never forge ahead with cutover just because an incident bridge is open.

## 9. Selecting Immediate Stabilization Actions

First actions typically aim to curb impact and preserve state—not necessarily fix root causes immediately.

Common options:

- Hold: pause the next step.
- Freeze: stop changes or new writes within defined scope.
- Isolate: quarantine faulty instances, tenants, regions, or integrations.
- Drain: stop new intake and finish/hand off in-flight work.
- Disable: turn off features or integrations via tested controls.
- Throttle: cap traffic/concurrency to protect dependencies.
- Queue: buffer work if semantics and capacity allow.
- Fail over: switch to a verified backup component.
- Route back: return traffic to legacy systems when compatible.
- Preserve: save logs, checkpoints, snapshots, and evidence.
- Escalate: engage authorities, SMEs, or vendors.
- Communicate: broadcast status and next update.

Every action must specify scope, owner, needed permissions, and side effects. For example, write freezes protect consistency while growing queues; throttling protects databases while stretching processing times.

## 10. Designing Decision Branches

Never use one blanket "roll back on error" rule. Model choices around live system state.

~~~mermaid
flowchart TD
    A[Unplanned trigger] --> B[Hold side-effecting steps]
    B --> C[Assess impact and data state]
    C --> D{Safety, security, or data integrity risk?}
    D -->|Yes| E[Containment and incident process]
    D -->|No| F{Can safely proceed within buffer?}
    F -->|Yes| G[Mitigate and re-verify gate]
    F -->|No| H{Is rollback still safe and tested?}
    H -->|Yes| I[Approve and execute rollback]
    H -->|No| J[Select alternate contingency/recovery]
    G --> K{Acceptance criteria pass?}
    I --> L[Verify prior state]
    J --> M[Hold safe state, recovery/forward fix]
    E --> N[Incident command and communication]
    K -->|Yes| O[Decision authority authorizes continuation]
    K -->|No| H
    L --> P[Close cutover or create new plan]
    M --> P
    N --> P
~~~

Decision branches must factor in rollback boundaries, committed writes, external side effects, capacity, vendors, and business windows. Whenever state is ambiguous, prioritize preservation and reconciliation before writing more data.

## 11. Contingencies When Schedules Slip or Windows End

Tasks can stretch due to slow networks, vendor approvals, data volumes, retries, or extended verification.

### Triggers

- Critical tasks exceed duration or buffers.
- Critical path slippage breaches the maintenance window.
- Insufficient time remains for smoke tests, reconciliation, and rollback.
- Approvers or vendor support hours are about to end.
- Incoming shift lacks qualified handover coverage.

### Actions

1. Record actual start/end times and delay reasons.
2. Cutover Lead holds dependent tasks and recalculates the critical path.
3. Data/Technical Lead establishes current state and incurred side effects.
4. Check if sufficient time remains for validation and rollback.
5. Evaluate scope reduction or moving to another maintenance window.
6. Notify business, support, vendors, and users per plan.
7. Decision authority selects continue, hold, abort, or reschedule.
8. Update timelines, owners, communications, and risk registers.

Never compress validation to recover lost time. If insufficient time remains for safe verification and recovery, stop cutover per plan.

## 12. Contingencies When Migration or Data Reconciliation Fails

These are high-risk scenarios because data may have been copied, transformed, or written across multiple stores.

### Triggers

- Invalid backups/checkpoints.
- Replication lag breaches limits.
- Migration jobs error out or stall mid-batch.
- Row counts, checksums, or business invariants mismatch.
- Duplicates, orphans, or missing records appear.
- Source and target accept writes outside design.
- Unclear which transactions committed.

### Immediate Actions

- Hold traffic/write switches per defined controls.
- Save checkpoints, offsets, batch IDs, and migration logs.
- Never re-run full jobs without confirming idempotency.
- Identify the authoritative source of truth at failure time.
- Isolate affected records or partitions.
- Engage Data Lead, DBA, Application Owner, and Scribe.
- Assess RPO/RTO and continuation viability.

### Resolution Branches

- **Resume:** only when jobs support checkpoint/resume and prior data is verified.
- **Retry batch:** only when operations are idempotent or deduplicated.
- **Reverse sync:** when target accepted writes and a tested reverse sync exists.
- **Restore:** restore to an isolated target and verify data before promotion.
- **Reconcile/replay:** identify deltas and replay events respecting ordering/semantics.
- **Abort:** keep old system as source of truth if writes have not switched and rollback stays safe.
- **Forward fix:** repair target when reverting to old source loses or corrupts data.

Never route traffic back to the old database once the target accepts writes without a sync plan. Never wipe targets or backups to "start fresh" before preserving evidence and checkpoints.

## 13. Contingencies When Deployment or Startup Fails

Deployment failures can stem from artifacts, configs, secrets, schemas, resources, permissions, or dependencies.

### Triggers

- Wrong image/artifact digest.
- Startup or readiness fails within budget.
- Crash loops, OOMs, or flapping probes.
- Schema/API incompatibilities.
- Invalid secrets/certificates.
- Failed migration scripts.
- Error rates or latency breach canary guardrails.

### Actions

1. Hold rollout and stop traffic expansion.
2. Identify affected versions, configs, secret references, and instances.
3. Inspect deployment events, startup logs, and readiness.
4. Preserve healthy replicas/versions wherever possible.
5. Check whether schemas and data already changed.
6. Choose app rollback, feature disablement, or forward fix per compatibility.
7. Run smoke tests and SLIs post-action.
8. Resume rollout only once gates re-pass.

If schemas expanded backward-compatibly, rolling back the application stays safe. If schemas contracted or new data formats emerged, assess compatibility before reverting.

## 14. Contingencies When Networks or Dependencies Fail

A dependency may fail outright or degrade in one region, tenant, or protocol.

### Triggers

- DNS lookups fail or resolve wrong endpoints.
- TCP connect/read timeouts or connection resets spike.
- TLS/mTLS handshakes fail.
- Databases/brokers/caches unavailable.
- Providers return rate limits or 5xx.
- Asymmetric one-way network failures.
- Dependency latency breaches timeout budgets.

### Actions

- Isolate the failing layer: DNS, network, TLS, protocol, or application.
- Hold adding traffic to the failing dependency.
- Throttle concurrency/retries to prevent overload.
- Check provider status and network changes.
- Switch to degraded mode or verified alternate endpoints.
- Log request IDs and correlation IDs safely.
- Open vendor cases per entitlements if needed.
- Verify reconnects, queue drains, and business flows post-recovery.

### Preventing Retry Storms

Retries require deadlines, attempt caps, exponential backoff, jitter, and retry budgets. When dependencies recover, never let all instances reconnect or replay backlogs simultaneously. Rate-limit warm-ups and replays.

## 15. Contingencies When Security or Access Anomalies Occur

Access issues may simply reflect missing permissions—or signal credential compromise or unauthorized actions. Never conflate the two.

### Access Gaps During Cutover

For instance, an operator lacks rights to view deployment history or reach production portals. Actions:
- Hold steps needing that privilege.
- Check roles and resource scopes.
- Page IAM/Security owners per escalation.
- Use pre-approved alternate operators if available.
- Never share accounts or grant broad admin rights to bypass blockers.
- Log audits and update task owners.

### Security Incidents

Triggers include:
- Secrets/tokens appearing in logs or evidence.
- Credentials used from unknown origins.
- Unapproved privileged actions.
- Data exfiltration or access anomalies.
- Compromised or suspected leaked certificates/keys.

Actions:
1. Transition to security incident processes.
2. Hold cutover and preserve audits/logs.
3. Isolate or revoke credentials per Security directives.
4. Assess scope, principals, resources, and data.
5. Never delete logs or reuse suspected compromised secrets.
6. Coordinate over restricted channels.
7. Resume only after Security authority confirms containment and safety.

## 16. Contingencies When Vendors or Partners Fail to Respond

Vendors may miss maintenance windows, fail to verify entitlements, respond slowly, or suffer outages.

### Pre-Preparation

- Support plans, severity mappings, and account references.
- Primary/backup contacts and emergency channels.
- Vendor case templates, internal incident IDs, and diagnostic checklists.
- Support windows, timezones, and escalation targets.
- Alternate providers/fallbacks if available.
- Shareable data rules and redaction needs.
- Internal case-tracking owners.

### When Vendors Do Not Respond

- Open cases via official channels and log case IDs.
- Confirm severity/entitlements.
- Escalate per support plans upon missing response targets.
- Do not wait passively on vendors if safe internal mitigations exist.
- Hold degraded/paused states if critical dependencies lack workarounds.
- Evaluate rescheduling or narrowing scope.
- Remember vendor response targets do not equal resolution times.

If a vendor is a critical dependency without a tested fallback, never treat support promises as readiness evidence.

## 17. Contingencies When Staff, SMEs, or Decision Authorities Are Missing

Plans relying on single individuals fail when those people become unreachable during cutover.

### Triggers

- Critical roles miss bridge start times.
- Primary approvers fail to respond.
- Sole SMEs are unavailable.
- Executors lack permissions or training.
- Next shift cannot accept handover.
- Vendor coordinators or comms owners absent.

### Actions

- Activate designated backups.
- Check permissions and competency before assigning tasks.
- Reassign tasks to qualified personnel per RACI.
- Reduce scope if SMEs for a feature/region are absent.
- Hold unsafe actions lacking authority.
- Log coverage gaps and gate impacts.

Never assign privileged actions or data recovery to unverified substitutes just to keep schedule.

### Single-Person Dependencies

Critical tasks require at least one backup who knows the runbook and holds permissions. Drills should test primary-unavailable scenarios to validate substitution.

## 18. Contingencies When Capacity or Traffic Exceeds Projections

Real traffic, batch replays, or reconnect storms can surpass forecasts.

Triggers:
- CPU/memory/connection saturation breaches guardrails.
- Queue lag or oldest message age climbs fast.
- Provider quotas/rate limits near exhaustion.
- Error rates/latency rise with cohort expansion.
- Autoscalers lag or scale-out overloads dependencies.

Actions:
- Halt traffic expansion.
- Throttle or shrink cohorts per feature/routing policies.
- Disable secondary workloads or non-critical features per runbooks.
- Cap batch/replay concurrency.
- Scale per tested capacity plans and verify quotas.
- Watch SLIs alongside business success.
- Resume expansion only once headroom and dependency loads stabilize.

Never raise replicas, connection pools, and retry concurrency simultaneously without totaling aggregate load on databases/providers.

## 19. Contingencies When Communications or Monitoring Fails

Cutovers lose coordination if bridges, chat, paging, or dashboards break.

### Communications Outages

- Maintain out-of-band backup channels.
- Keep role/contact rosters and caller verification methods.
- Designate backup broadcasters.
- Log timestamps and decisions in an alternate system of record.
- Switch to voice/phone trees per policy if bridges fail.
- Sync timelines and decision logs back once primary channels recover.

### Monitoring Outages

If telemetry cannot confirm gates:
- Stop increasing traffic.
- Use pre-approved independent synthetic/black-box checks.
- Inspect logs/audits and business transactions.
- Record telemetry blackout durations.
- Restore pipelines and inspect data gaps.
- Never pass a gate simply because zero alerts fired.

Monitoring with no data is `unknown`, never `healthy`.

## 20. Defining the Point of No Return for Rollback

Rollback loses viability once data or side effects pass reversible states.

For every phase, document:
- Pre/post data states.
- Authoritative source of truth.
- Whether writes hit the target.
- Whether external events, payments, emails, or webhooks emitted.
- Whether schemas stay backward-compatible.
- Whether reverse sync or replay works.
- Valid backups/checkpoints.
- Realistic rollback and validation durations.
- Authorized decision makers.

### Rollback Boundaries

Define boundaries such as:
- Before switching writes.
- After shifting traffic before writes occur.
- After target takes writes while dual-write/reverse sync holds.
- After irreversible external side effects fire.
- After old sources decommission or purge data.

At each boundary, specify viable options. Beyond safe rollback, contingencies may include forward fixes, isolation, restoring to fresh targets, or running degraded modes.

## 21. Managing Ambiguous Data and Transaction Outcomes

Dropped connections or timeouts do not prove transactions failed to commit. Plans must determine states and prevent duplicate side effects.

Steps:
1. Retain operation IDs, idempotency keys, and correlation IDs.
2. Never re-submit as brand-new transactions.
3. Query state from sources of truth or providers.
4. Reconcile events, databases, outboxes/inboxes, and webhooks.
5. Retry using identical idempotency keys if protocols support them.
6. Route ambiguous transactions to reconciliation queues.
7. Assign exception-handling owners.
8. Confirm terminal states before reopening writes/traffic.

For payments, fulfillment, or notifications, external side effects may be impossible to "roll back." Require business-approved compensation or reconciliation flows.

## 22. Contingency Communication Plans

Each scenario must name recipients, channels, and update cadence. Never wait for root cause before broadcasting impact status.

### Audiences

- Cutover bridge and task owners.
- Service owners, SRE/on-call, and incident command.
- Business owners and operations teams.
- Service desk/support and customer success.
- Affected users/customers.
- Vendors/partners.
- Security/privacy/legal where relevant.
- Management or risk authorities.

### Update Content

- Current status and verified scope.
- Service or user impact.
- Actions underway.
- Hold/continue/rollback/contingency decisions.
- Unknowns or items under investigation.
- Required user actions.
- Support channels and next update timestamp.

Use factual phrasing; never speculate on root causes or promise ungrounded recovery ETAs. The Communications Lead publishes facts confirmed by the Incident Commander/Cutover Lead per policy.

## 23. Designing Contingency Playbooks

Playbooks must let operators identify branches and act without re-deriving the entire plan.

### Playbook Structure

| Field | Content |
|---|---|
| Scenario ID/name | Identifier and description |
| Phase/scope | When and what is affected |
| Trigger | Metrics/events/conditions and thresholds |
| Severity | Impact level and escalation |
| First responder | Role receiving triggers |
| Decision authority | Branch decision maker |
| Immediate containment | Actions holding safe state |
| Diagnostic steps | How to isolate cause/scope |
| Branches | Continue, wait, shrink scope, fallback, abort, rollback, or recovery |
| Preconditions | Access, backups, resources, and dependencies |
| Stop conditions | When to halt operations |
| Communication | Audiences, channels, cadence |
| Exit criteria | Conditions to recover and rejoin plan |
| Evidence | Timestamps, logs, metrics, approvals, and decisions |
| Owner/review date | Maintainer and review schedule |

### Execution Flow

1. Confirm trigger and scope.
2. Notify Cutover Lead/Incident Commander.
3. Hold subsequent side-effecting steps.
4. Preserve state and evidence.
5. Assess impact, data state, and rollback boundaries.
6. Select branch per authority.
7. Execute containment/mitigation.
8. Verify outcomes.
9. Update communications and timelines.
10. Decide resume, reschedule, rollback, or incident escalation.
11. Log actions and lessons learned.

## 24. Sample Go-Live Contingency Matrix

| Scenario | Trigger | First Action | Decision/Owner | Handling Path |
|---|---|---|---|---|
| Delayed migration | Misses checkpoint before deadline | Hold traffic switch, save checkpoint | Cutover Lead + Data Lead | Wait in buffer, shrink scope, or reschedule |
| Reconciliation mismatch | Counts/checksums/invariants fail | Hold write freeze, preserve source/target | Data Lead + Service Owner | Reconcile, replay, restore, or abort |
| App startup failure | Readiness misses budget | Stop rollout, keep healthy replicas | Technical Lead | Forward fix or roll back if schema allows |
| Dependency outage | Timeouts/5xx cross threshold | Throttle, hold cohort, check provider | Incident/Cutover Lead | Degraded mode, fallback, or hold |
| Certificate mismatch | TLS handshakes fail in a region | Stop routing to faulty endpoint | Security/Platform Lead | Fix chain/config, route to verified endpoint |
| Unresponsive vendor | Misses response target or broken emergency channel | Open/escalate case, hold safe state | Vendor Coordinator + Service Owner | Internal workaround, reschedule, or no-go |
| Missing approver | No decision authority at gate | Hold gate | Cutover Lead | Call alternate approver or reschedule |
| Credential exposure | Secrets leak outside secret store | Hold cutover, preserve audits | Security Lead | Contain, revoke/rotate, incident response |
| Capacity overload | SLIs/saturation breach guardrails | Stop traffic expansion, throttle | SRE/Technical Lead | Shrink cohort, controlled scale, or rollback |
| Monitoring outage | Missing telemetry needed for gates | Hold traffic increases | SRE Lead | Restore telemetry or use approved independent checks |
| Communication outage | Main bridge/chat unusable | Switch to backup channel | Cutover Lead | Voice/phone tree and sync decision log |
| Rollback impossible | Target accepted writes incompatible with old source | Hold target, stop further steps | Service/Data Owner | Forward fix, reconcile, or recovery path |

This table is a starting point. Every critical scenario needs a dedicated playbook with service-specific commands, permissions, thresholds, and test evidence.

## 25. Ensuring Staffing, Permissions, and Tooling Readiness

A plan is viable only if people, permissions, and tools exist to execute it.

Verify:
- Primary/secondary on-call and backup roles.
- Incident Commander, Cutover Lead, scribe, and communications.
- SMEs for database, network, security, application, and vendors.
- Production access, JIT/break-glass, and approvers.
- Backup/restore tooling and target capacity.
- Traffic routing, feature flags, and isolation controls.
- Monitoring, paging, and backup channels.
- Vendor entitlements and account support.
- Runbooks, contact lists, and decision authorities.
- Test data and evidence storage.

For every privileged action, identify authorized actors and auditing. Never rely on shared accounts or unbacked individuals.

## 26. Drilling and Validating Contingencies

Documents alone do not prove execution readiness. Choose drills matching risk levels.

| Format | Goal | Limitation |
|---|---|---|
| Tabletop | Check triggers, decisions, roles, and comms | Does not test technical execution |
| Walkthrough | Executors trace runbooks and access | Does not always test live behavior |
| Simulation | Test workflows, alerts, and routing in simulated setup | Limited by environment fidelity |
| Technical drill | Execute failovers, restores, routing, or credential changes | Needs clear scope, approval, and rollback |
| Game day | Test end-to-end coordination under controlled conditions | Does not cover every failure mode |

### Validation Criteria

- Triggers detected accurately.
- Alerts reach right people and backups.
- Decision authorities identified clearly.
- Holds/containment cause no extra side effects.
- Executors hold needed permissions and runbooks.
- Selected branches execute within required timeframes.
- Data invariants and service SLIs preserved.
- Communications hit right audiences and cadence.
- Exit criteria verified.
- Evidence and actions archived completely.

### Testing Hard Branches

Prioritize drilling:
- Primary unavailable.
- Unresponsive vendor.
- Crossed rollback boundaries.
- Unknown data state.
- Unavailable monitoring/communication channels.
- Concurrent multi-dependency failures.
- Mid-cutover shift handovers.
- Primary contingency failing too.

Never inject faults into production without dedicated procedures and authority. Production game days require approved scope, blast radius, stop conditions, observers, and rollback.

## 27. Tracking Timings, RTO/RPO, and Recovery Windows

Contingencies must execute within remaining cutover time and recovery objectives.

Log:
- Time to detect.
- Time to confirm impact.
- Time to decide.
- Time to start containment.
- Time to execute fallback/rollback/recovery.
- Time to verify business flows.
- Actual RTO vs. target.
- Actual RPO and potential data-loss watermark.
- Vendor response times where dependent.
- Remaining time in the maintenance window.

Never confuse response time with resolution time. Even if a vendor replies within SLA, multi-hour restoration can still breach RTO.

### Rollback Windows

At each phase, calculate time required to:
- Stop writes/traffic.
- Lock checkpoints.
- Revert routing/config.
- Restore or reverse-sync if needed.
- Verify data consistency.
- Run smoke/business tests.
- Notify users.

If remaining time is less than required to roll back and verify, do not enter higher-risk phases.

## 28. Managing Mixed States and Degraded Operations

During phased cutovers, old and new systems coexist. When a branch fails, verify whether mixed states remain supported.

Define:
- Which versions interact safely with which versions.
- Schema/API compatibility.
- Event formats and ordering.
- Session affinity and shared state.
- Data ownership across both systems.
- Write paths and conflict resolution.
- Feature flags and cohort mappings.
- Maximum duration to remain in mixed state.
- Conditions to return to a uniform state.

### Degraded Mode

If secondary features fail, preserve core functions. Document:
- Which features turn off.
- Which users/tenants are impacted.
- Which data or transactions queue.
- Time and capacity limits.
- Recovery/replay procedures.
- Approvers and communications.
- Exit criteria for degraded mode.

Never call a "degraded" state safe without backlog caps, data retention bounds, and handling owners.

## 29. Recording Decision Logs and Evidence During Response

When events unfold, timelines must let others reconstruct why the team picked a branch.

Log:
- Timestamps and timezones.
- Scenario/trigger.
- Service/version/environment/scope.
- Observed metrics/logs or evidence.
- Data and traffic states.
- Reporter, decision maker, and executor.
- Options weighed.
- Decision and rationale.
- Actions, results, and side effects.
- Communications sent.
- Exit criteria and verifier.
- Open risks/actions and next checkpoints.

Separate facts, hypotheses, and assumptions. Never log speculation as root cause. When gathering production evidence, protect sensitive data and retain links per policy.

## 30. Updating Plans After Invoking Contingencies

Once a response branch concludes:
1. Confirm service/data state.
2. Confirm ownership and monitoring returned to normal.
3. Reconcile transactions, queues, and external side effects.
4. Close the incident or move to problem management.
5. Record findings and root causes.
6. Update timelines, risk registers, and dependency maps.
7. Fix contingency playbooks if triggers/branches misfired.
8. Assign corrective actions with owners, deadlines, and acceptance criteria.
9. Re-drill critical branches.
10. Update readiness decisions and handovers.

If a contingency ran in production, never stop at editing docs. Verify measures worked without creating new risks.

## 31. Sample Contingency Record

Scenarios can be managed via tickets, runbooks, or equivalent data structures.

~~~yaml
scenario:
  id: CUT-CONT-DB-001
  name: "Replication lag exceeds threshold before write switch"
  phase: data-cutover
  scope:
    service: order-service
    environment: production
    target: order-db-new
  trigger:
    metric: replication_lag_seconds
    condition: "greater_than 90 for 5 minutes"
    source: "database-monitoring"
  severity: high
  expected_safe_state:
    - "Traffic has not shifted to target"
    - "Source database remains source of truth"
    - "Checkpoints and replication positions preserved"
  immediate_actions:
    - "Hold traffic switch"
    - "Capture replication status and migration checkpoint"
    - "Notify Cutover Lead and Data Lead"
  decision_authority: service-owner
  branches:
    - name: wait-within-buffer
      condition: "lag decreases and remaining window is sufficient"
      exit_criteria: "lag below approved threshold and reconciliation passes"
    - name: abort-cutover
      condition: "deadline reached or lag remains outside threshold"
      exit_criteria: "source remains authoritative and no target write is active"
  stop_conditions:
    - "Unknown write state"
    - "Source/target consistency cannot be established"
  communication:
    owner: communications-lead
    channel: cutover-bridge
    cadence: "every 15 minutes while active"
  evidence:
    - "replication metrics"
    - "migration checkpoint"
    - "decision log"
  owner: database-service-owner
  last_exercised: "2026-10-12"
  review_due: "2027-01-12"
~~~

Illustrative example; thresholds, metric names, authorities, and branches must reflect approved production values. Never include credentials or sensitive production data in playbooks.

## 32. Example: Vendor Payment Provider Outage During Go-Live Window

A service switches payment integration to a new provider. After shifting the first cohort, the provider starts returning timeouts and 5xx. Some requests may have processed on the provider side without responses reaching the app.

### Trigger and Containment

- Payment authorization error rate breaches guardrail.
- Provider status page reports regional degradation.
- Synthetic payment transactions fail.
- Cutover Lead halts cohort expansion.
- Payment Technical Lead holds `unknown`-status requests in a reconciliation queue.
- Communications Lead announces verified status; never claim transactions failed while status stays unknown.

### Decision

Service Owner and Business Owner assess:
- Is the old provider still authorized for traffic?
- Do old credentials and endpoints still work?
- Were any transactions captured/authorized on the new provider?
- Can traffic re-route without creating duplicate payments?
- Did vendor support acknowledge the case and severity?

Without idempotency/reconciliation evidence, never dump all traffic back solely to drop error rates.

### Recovery

- Query transaction statuses by provider reference.
- Reconcile requests/responses/webhooks.
- Route new transactions to verified providers if policy allows.
- Keep `unknown` transactions queued.
- Verify settlements and duplicate side effects.
- Reopen cohorts only after synthetic and business validations pass.
- Archive vendor cases, decisions, reconciliations, and remaining risks.

## 33. Example: Rollback No Longer Safe After Target Accepts Writes

A new application serves traffic for 20 minutes and writes data to a new schema. A defect then surfaces handling one order type. The old version fails to parse some new fields and cannot read all records.

### Actions

1. Stop increasing traffic and hold the current cohort.
2. Identify record types and counts written under the new schema.
3. Do not route all traffic back to the old version.
4. Data Lead evaluates reverse transformation or dual-read feasibility.
5. Technical Lead evaluates whether a small forward fix resolves the defect.
6. Business Owner determines which capabilities to temporarily disable.
7. Incident Commander coordinates if production is impacted.
8. Choose forward fix, feature isolation, or recovery to a compatible target.
9. Reconcile data and verify business invariants.
10. Only then decide whether to shift traffic or hold current state.

The lesson: rollback boundaries must be documented before go-live. A plan containing only a "revert version" button fails once data mutates.

## 34. Common Mistakes

- **Having only a rollback branch:** Ignores cases where rollback becomes unsafe.
- **Vague triggers:** Team lacks clarity on when to hold or escalate.
- **Unassigned decision authority:** Bridge debates while nobody holds decision rights.
- **Continuing cutover with missing evidence:** Turns uncertainty into production risk.
- **Failing to preserve checkpoints:** Loses ability to resume or reconcile.
- **Unbounded migration retries:** Causes duplicates or deeper data corruption.
- **Routing back after target writes:** Risks data loss or split-brain.
- **Waiting passively on vendors without internal mitigations:** Prolongs impact despite safe workarounds.
- **Missing backup owners:** One absence stalls the entire cutover.
- **Silencing alerts to cut noise:** Blinds team to real outages.
- **Broadcasting unverified root causes:** Misleads users and erodes trust.
- **Treating monitoring outages as healthy:** Missing telemetry means unverified state.
- **Omitting rollback and validation times:** Window expires before recovery finishes.
- **Skipping drills for hard branches:** Playbooks exist yet operators cannot run them.
- **Ignoring `unknown` transaction states:** Retries trigger duplicate side effects.
- **Closing contingencies without updating risks:** Same deviations recur.

## 35. Evidence Required in Operational Readiness Review

ORR must confirm the organization identified major unplanned scenarios and can execute corresponding responses.

| Evidence Area | Content | Review Question |
|---|---|---|
| Scenario inventory | Scenarios, phases, scope, impact, and owners | Have threats capable of making cutover unsafe been identified? |
| Triggers/thresholds | Metrics, events, windows, sources, and stop conditions | Do on-call staff know when to invoke branches? |
| Decision authority | Cutover Lead, Incident Commander, approvers, and alternates | Who holds rights to hold, roll back, or accept risks? |
| Playbooks | Immediate actions, branches, preconditions, and exit criteria | Can executors follow them step by step? |
| Data protection | Checkpoints, source of truth, idempotency, and reconciliation | Can data survive indeterminate states? |
| Rollback boundaries | Point of no return and post-boundary options | Do teams know when to forward-fix/recover instead of roll back? |
| Dependencies/vendors | Contacts, entitlements, fallbacks, and support evidence | Are responses ready if vendors/dependencies fail? |
| People/coverage | Primary/backup, SMEs, authorities, and access | Are staffing and permissions adequate during cutover? |
| Communications | Audiences, channels, cadence, and message owners | Do users and stakeholders stay consistently informed? |
| Monitoring | SLIs/SLOs, guardrails, alerts, and telemetry fallbacks | Can teams detect impact and verify recovery? |
| Rehearsals | Tabletops, simulations, technical drills, and findings | Have critical branches been tested? |
| Decision/evidence logs | Timestamps, actions, rationale, approvals, and outcomes | Can decisions be reconstructed after deviations? |
| Residual risks | Gaps, workarounds, owners, deadlines, and approvers | Are remaining risks accepted by proper authority? |
| Post-event actions | Root causes, corrective actions, and retests | Do lessons translate into improvements? |

### Pre-Go-Live Review Questions

- Do selected scenarios cover critical dependencies, data, people, vendors, and communications?
- Are triggers and thresholds measurable/observable with telemetry sources?
- Are stop conditions clear and bound to hold authority?
- Are decision authorities and alternates named for every critical scenario?
- Do playbooks specify immediate actions, branches, exit criteria, and evidence?
- Are data sources of truth, checkpoints, and unknown-transaction handling clear?
- Are rollback boundaries defined per phase and write state?
- Do options exist when rollback is unsafe or vendors go unresponsive?
- Do fallbacks/degraded modes define capacity, owners, and limits?
- Are primary/backup/SME permissions verified?
- Are backup communication channels and monitoring fallbacks available?
- Have critical scenarios been drilled with passing retests?
- Are RTO/RPO and rollback windows realistic?
- Do remaining risks carry owners, guardrails, deadlines, and approvals?
- Are decision logs, evidence, and post-event actions managed?

## 36. Pre-Go-Live Contingency Readiness Checklist

1. Have contingency, workaround, fallback, abort, rollback, and recovery been distinguished?
2. Do scenarios carry clear IDs, phases, scope, impact, and owners?
3. Do triggers/thresholds specify metrics, windows, sources, and verification criteria?
4. Can stop conditions fire before blast radius breaches limits?
5. Have decision authorities and alternate approvers been designated?
6. Does immediate containment preserve data and system state?
7. Are appropriate branches defined for continue, wait, shrink scope, degraded mode, fallback, abort, and recovery?
8. Are data sources of truth, checkpoints, idempotency, and reconciliation defined?
9. Do rollback boundaries explicitly state points of no return and post-boundary paths?
10. Do dependencies, vendors, quotas, and emergency support have fallbacks/escalations?
11. Do primary/secondary on-call, SMEs, communications, and scribes have coverage?
12. Are production access, JIT/break-glass, and auditing verified?
13. Does the communication plan specify audiences, backup channels, cadence, and owners?
14. Do monitoring outages have pre-approved alternative verification paths?
15. Do RTO/RPO, recovery durations, and maintenance windows allow sufficient validation time?
16. Do playbooks specify preconditions, actions, expected results, exit criteria, and evidence?
17. Have critical scenarios undergone tabletop/simulation/technical drills?
18. Have stop/abort/rollback paths been rehearsed within safe scope?
19. Do residual risks carry owners, approvers, expiries, and guardrails?
20. Is there a post-contingency process to update findings, risks, runbooks, and retests?

Preparing contingency plans for unplanned situations helps go-live teams maintain control whenever expected sequences break down. When scenarios carry crisp triggers, decision rights are clear, data states stay protected, branches define actions and exit criteria, and staffing, vendors, monitoring, and communications all hold fallbacks, organizations can halt, recover, or proceed grounded in evidence and hand over production safely.
