# Rollback, Failover, and Recovery Verification Drills

## Learning Objectives

After completing this lesson, learners will be able to:

- Distinguish rollback, roll-forward, failover, failback, restore, and recovery verification.
- Define objectives, scope, assumptions, authority, and safety conditions before running a drill.
- Choose the appropriate drill format: tabletop, simulation, sandbox, staging, game day, or controlled production exercise.
- Design rollback plans for applications, configurations, feature flags, database schemas, and infrastructure.
- Evaluate compatibility between current versions, prior versions, and data state.
- Execute pre-rollback decision gates: target, artifact, operation state, data migration, dependencies, and blast radius.
- Distinguish technical failover from transferring data ownership; verify fencing, quorum, writer identity, and split-brain prevention.
- Evaluate recovery point, replication lag, RPO, RTO, and business impact before shifting regions.
- Verify data integrity, transaction correctness, queue state, idempotency, and critical user journeys post-recovery.
- Distinguish service available, mitigated, recovered, stable, and fully restored.
- Plan failbacks with conditions, approvals, data reconciliation, and their own rollback path.
- Establish stop conditions, abort authority, observer evidence, communication, and cleanup.
- Score drills using observable criteria, record findings, and create actions with owners, deadlines, and retests.
- Avoid using drills as an excuse to run unapproved production changes or cause real data loss.

This lesson belongs to the **Drills and Training** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capability from **detection, impact severity classification, and establishing Incident Command through investigation, mitigation, and recovery verification**, while developing **emergency communication, blameless postmortems, runbook improvement, and response drills**. This lesson helps incident teams practice three critical decisions: reverting to a previous deployment state, shifting workloads to standby capacity, and proving the service/data recovered against business criteria.

> **Principle:** Rollback, failover, and recovery carry their own risks. Drills must verify preconditions, authority, data safety, blast-radius controls, stop conditions, and recovery evidence. A completed command or green health check does not automatically prove safe recovery.

## 1. Why Drill Rollback, Failover, and Recovery?

During incidents, teams often act under incomplete information. Runbooks may read cleanly in theory without having been tested against current topology, permissions, data, and dependencies. Questions that surface only during drills include:

- Does rollback select the right artifact, config, and target?
- What state is the deployment controller in if the previous command timed out?
- Is the new schema compatible with the older application version?
- Can data be rolled back, or only the application binary?
- Does the standby region have enough capacity, dependencies, and access?
- Has the source writer been fenced before promoting a replica?
- Is the recovery point within RPO and confirmed by Data authority?
- Do queues, retries, and background workers create duplicate side effects?
- Are user journeys and data invariants verified after the service comes back up?
- Could failback trigger split-brain or overwrite newer data?

Drills reveal gaps while runbooks, tooling, permissions, and architecture can still be fixed. The goal is generating evidence of controlled recovery, not executing as many steps as possible.

## 2. Distinguishing Recovery Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Rollback** | Revert a component/change to a prior version or config | Roll back a release causing elevated errors |
| **Roll-forward** | Fix the current state with a new change | Deploy a compatible hotfix |
| **Failover** | Shift serving to a standby instance/zone/region | Shift traffic to Region B |
| **Failback** | Return workloads to the preferred location or config once stable | Move from Region B back to Region A |
| **Restore** | Recover data/systems from backups or snapshots | Restore database into a clean environment |
| **Recovery** | Return service and data to a state meeting defined criteria | Critical transactions operate accurately |
| **Reconciliation** | Compare and resolve data/state discrepancies | Reconcile transactions during replication lag window |
| **Mitigation** | Reduce impact while root cause or long-term fix is incomplete | Disable failing feature |

These terms are not synonyms. Rolling back an application does not ensure the database schema or data reverted. Failover does not equal restore. A service may be mitigated without being recovered. Failback is a brand-new change requiring independent evaluation.

## 3. Starting from Service Recovery Objectives

Before designing a drill, identify:

- Critical user journeys and business capabilities.
- Service owner and dependency owners.
- Relevant SLIs/SLOs.
- Approved RTO and RPO.
- Data classes and integrity/durability requirements.
- Regions, zones, clusters, and failure domains.
- Recovery architecture and control-plane dependencies.
- Decision authority, approvals, and emergency delegation.
- Criteria for declaring mitigated, recovered, and stable.
- Known exceptions or residual risks.

RTO/RPO must come from service requirements and active policy. Never invent targets inside a drill to make results look passing.

### 3.1. RTO and RPO

- **RTO (Recovery Time Objective):** target duration to restore a defined service or capability.
- **RPO (Recovery Point Objective):** acceptable data loss or reconstruction window, typically expressed as a time interval or recovery point.
- **Actual recovery time:** observed duration until recovery criteria are verified.
- **Actual recovery point:** actual recovered data state, backed by evidence.

RTO/RPO must map to a concrete service/capability and measurement method. An API may respond within RTO while transaction reconciliation remains incomplete.

## 4. Choosing Drill Format by Claim to Verify

| Format | Suited to Verify | Limitations |
| --- | --- | --- |
| **Tabletop** | Decisions, role clarity, approvals, communication | Does not prove technical commands |
| **Facilitated simulation** | Cross-workstream coordination via injects | Tools and consequences may be simulated |
| **Sandbox drill** | Runbooks, commands, restores, and validation in isolation | May differ from production topology |
| **Staging exercise** | Integrations, deployments, failover paths pre-production | Data/load may not be representative |
| **Game day** | People and systems coordinating within controlled scope | Requires governance, stop conditions, observers |
| **Production exercise** | Specific resilience claim in controlled production | High risk; run only under approval/experiment policy |

If the goal is testing decision rights, a tabletop may suffice. If the goal is proving a database restore meets RTO/RPO, run a technical restore drill in an appropriate environment. Match evidence type to the claim.

## 5. Classifying Rollback by Change Layer

Rollback can span multiple layers:

- Application binary/container image.
- Configuration or feature flags.
- Infrastructure-as-code.
- Database schema.
- Data migrations/backfills.
- Queue consumer/producer contracts.
- Identity, certificate, or secret rotations.
- Network routes, DNS, or traffic policies.
- Platform/controller versions.

Do not assume every layer can revert to a prior state. Before the drill, document rollback targets, versions, compatibility, and data consequences.

## 6. Application Rollback and Artifact Provenance

Safe rollback requires knowing precisely which artifact is known-good:

- Build ID and immutable digest.
- Source revision.
- Dependency/library versions.
- Runtime/base image.
- Config and feature flag state.
- Deployment manifest.
- Signing/provenance results.
- Regions/environments where it previously ran cleanly.
- Known incompatibilities.
- Rollback owner and approval.

Do not rely on mutable tags as sole artifact proof. In drills, verify digest and target before acting. If the prior artifact is no longer retained or is incompatible with current state, rollback may be unsafe.

## 7. Configuration and Feature Flag Rollback

Config rollbacks are often fast, yet can affect multiple services sharing configuration.

Check:

- Does the prior config version still exist?
- Is scope a single service, tenant, region, or global?
- Does the old config reference expired secrets or endpoints?
- Are current binaries compatible with old config schemas?
- Do feature flags use server/client caches?
- Is there propagation delay?
- Can rollback target one cohort at a time?
- Do metrics confirm flag state and user outcome?

Turning a feature flag OFF does not always halt activity immediately. Background jobs, cached assignments, or in-flight requests may persist. Drills must verify runtime state and side effects.

## 8. Database Migrations: Rollback Is Not Simply Running Down-Migrations

Database migrations are among the highest-risk sources in rollbacks.

Change types:

- Additive schema: adding tables/columns/indexes.
- Destructive schema: dropping/renaming columns or constraints.
- Data transformations/backfills.
- Changes in encoding, precision, or semantics.
- Index/partition migrations.
- Producer/consumer contract changes.

A migration may be irreversible once new data is written or old data is dropped. Before drilling, verify:

- Does the old binary run against the new schema?
- Does the new binary run against the old schema?
- Is the migration destructive?
- Is there a tested backup/restore point?
- Are dual-reads/dual-writes or compatibility windows in place?
- Is there a reconciliation or forward-fix plan?
- Who is the Data authority?

### 8.1. Expand-Contract Pattern

One way to reduce risk is splitting migrations into phases:

1. **Expand:** add new structures while remaining compatible with old versions.
2. Deploy applications reading/writing via compatibility strategy.
3. Backfill and verify data.
4. Shift traffic/consumers to the new schema.
5. Monitor over a compatibility window.
6. **Contract:** drop old structures only after confirming zero remaining consumers.

During the compatibility window, application rollback is safer because the old schema remains intact. Never run contract before rollback windows and dependencies are evaluated.

## 9. Rollback or Roll-Forward?

Neither choice fits every incident.

| Criterion | Rollback | Roll-Forward |
| --- | --- | --- |
| Known-good state | Requires verified prior artifact/config | Requires hotfix or new change |
| Data/schema | May be incompatible with newly written data | Can repair current compatible state |
| Speed | Fast if rollback path is tested | Depends on build/test/deploy |
| Risk | Reintroduces old bugs or breaks compatibility | Adds changes amid uncertainty |
| Reversibility | Depends on migrations and state | Needs rollback plan for hotfix |
| Best fit | Clear regression, safe rollback path | Irreversible schema/data or clear small fix |

Decision records must capture evidence, options, risks, authority, operator, stop conditions, and verification. Never roll back solely assuming "the prior version is always safe."

## 10. Pre-Rollback Preflight Gate

Before executing rollback, verify:

1. Incident and service scope are correct.
2. Target environment, cluster, region, and tenant are exact.
3. Previous deployment operation has finished or its state is determined.
4. Target artifact/config is immutable and verified.
5. Schema/data compatibility assessed.
6. Dependency and version compatibility confirmed.
7. Blast radius and traffic scope clear.
8. Approval/authority obtained.
9. Operator and observer assigned.
10. Stop conditions and rollback-of-rollback/forward-recovery path clear.
11. Monitoring and business verification ready.
12. Communication and decision log updated.

If operation state is UNKNOWN, do not blindly trigger an opposing operation. Query operation ID/runtime state via approved sources, or stop and escalate.

## 11. Executing Controlled Rollback

A general sequence:

- IC confirms decision and scope.
- Technical lead confirms approach and preconditions.
- Change authority approves per policy.
- Operator verifies target/environment and artifact.
- Observer records pre-change state.
- Execute in observable steps.
- Inspect outputs and operation state after each step.
- Watch SLIs, error rates, latency, queues, and data signals.
- Halt if a stop condition triggers.
- Verify critical user journeys and residual risks.
- Record outcome and hand over.

Do not bundle multiple irreversible operations into one big command without clear justification and guardrails. For multi-region/cohort rollouts, use staged rollback where policy and architecture permit.

## 12. Rollback Operation Timeouts and Unknown States

A timed-out rollback command does not prove the operation failed. The controller may keep executing after the client disconnects.

In drills, check:

- Is there an operation ID?
- Can state be queried from an independent control plane?
- Are Pending/Running/Completed/Failed/Unknown states exposed?
- Would retrying spawn a duplicate operation?
- Are locks/idempotency enforced?
- Can operators verify the current active target and revision?
- Does the runbook cover control-plane unresponsiveness?

When state is unknown, avoid blind retries. Gather read-only evidence, time-box checks, and escalate to the owner. This is an essential capability to score in drills.

## 13. Failover Transfers Ownership and Traffic

Failover may shift one or more layers:

- User traffic.
- Application workloads.
- Database writer/leader.
- Queue consumer ownership.
- Object storage endpoints.
- DNS/service discovery.
- Control-plane authority.
- Identity/KMS dependencies.

Shifting traffic does not automatically shift data ownership. A region with green health checks is not necessarily eligible for writes. Failover plans must specify ordering and gates per layer.

## 14. Fencing and Preventing Split-Brain

Before promoting a new writer, prevent the old writer from continuing writes. This is fencing.

Mechanisms include:

- Monotonically increasing leases/epochs/terms.
- Quorum-based leader election.
- Storage-level fencing tokens.
- Verified network isolation.
- Revoking credentials/permissions on the old writer.
- Control-plane state and audit evidence.
- Provider-supported fencing mechanisms.

DNS changes or disabling health checks are not proof of fencing. If the source region is unobservable, use an independent mechanism proving the source cannot write. Never promote a new writer while ownership is ambiguous unless an explicit emergency policy was approved by authority with formal risk acceptance.

### 14.1. Split-Brain

Split-brain occurs when multiple nodes/regions simultaneously believe they are the writer or leader, risking conflicting writes, lost updates, duplicate transactions, and complex reconciliation. Drills must test both prevention and detection, not merely traffic-shift speed.

## 15. Evaluating Replicas and Recovery Points

Before promotion, verify:

- Replication mode: synchronous/asynchronous.
- Replication lag and metric freshness.
- Last committed position/LSN/offset.
- Last durable transaction.
- Source writer state.
- Replica replay state.
- Data consistency/consensus state.
- Recovery point confirmed by Data authority.
- RPO exposure.
- Queue/message offsets and consumer state.
- Backup alternatives if replicas are insufficient.

Lag metrics can be stale or fail to reflect committed durability. Record source, timestamp, uncertainty, and data scope. Never turn estimates into facts.

## 16. Failover Preflight Gate

General checklist:

- [ ] Target region/zone identified and within scope.
- [ ] Target capacity and quotas cover projected load.
- [ ] Network, DNS, identity, KMS, and secrets ready.
- [ ] Data replication/recovery point verified.
- [ ] Source writer/consumer fenced.
- [ ] Data authority and business authority engaged where required by policy.
- [ ] Change/DR approvals valid.
- [ ] Traffic shift plan includes steps, percentages/cohorts, and stop conditions.
- [ ] Queue/retry/idempotency behavior understood.
- [ ] Monitoring, synthetics, and business tests ready.
- [ ] Rollback/failback paths and residual risks clear.
- [ ] Stakeholder communication prepared.

If the target region is healthy but lacks capacity, choose a degraded mode or cohort-based traffic shift if policy allows. Never shift 100% of traffic merely because a health endpoint passes.

## 17. Executing Phased Failover

Depending on architecture, sequence may include:

1. Confirm incident scope and decision authority.
2. Freeze unrelated changes.
3. Fence source writer/consumers.
4. Confirm recovery point and promotion approval.
5. Promote target or activate standby.
6. Verify dependencies, secrets, certificates, and service discovery.
7. Shift traffic as planned.
8. Run synthetic and business transaction tests.
9. Monitor SLIs, capacity, error rates, and data integrity.
10. Expand traffic when gates pass.
11. Log residual risks, degraded features, and review times.
12. Hand over with owners and decision log.

Exact ordering depends on the system. Some architectures promote data before routing app traffic; others hold apps read-only until data gates pass. Runbooks must reflect real topology.

## 18. Traffic Shifting and Blast-Radius Control

Common strategies:

- DNS weight/record updates.
- Global load balancers.
- Service mesh routing.
- Regional gateways.
- Tenant/cohort routing.
- Feature flags or application-level routing.
- Queue consumer ownership shifts.

Each strategy has distinct propagation delays, caching, connection draining, and sticky-session behaviors. Drills should measure:

- Propagation time.
- Traffic percentage reaching target.
- Residual traffic still hitting source.
- Session/connection behavior.
- Capacity and saturation.
- Error ratio by cohort.
- Duplicate/retry side effects.

Ramp traffic incrementally where policy permits. Each step needs metric gates and stop conditions; never advance merely because the previous step did not fail immediately.

## 19. Verifying Target Capacity and Dependencies

A target may look fine while idle yet fail under real traffic.

Verify:

- Compute/memory headroom.
- Database connections and storage IOPS.
- Queue throughput.
- Network egress/ingress.
- Provider quotas and rate limits.
- KMS/identity/DNS.
- Certificate and secret availability.
- Observability/paging.
- External dependency allowlists.
- Autoscaling behavior and warm-up time.

Capacity models must account for peak load, retry amplification, and post-failover background catch-up—never just instance counts.

## 20. Recovery Verification: Health Does Not Equal Recovery

Distinguish these states:

- **Reachable:** endpoint accepts connections.
- **Healthy:** technical health checks pass.
- **Mitigated:** impact reduced per temporary criteria.
- **Recovered:** critical user/data criteria met.
- **Stable:** maintained continuously over a stability window.
- **Fully restored:** functionality, redundancy, monitoring, and operational readiness returned to expected levels.

A service can be reachable without processing transactions, healthy while backlogs sit undrained, or recovered in one region while redundancy remains lost.

## 21. Recovery Verification Criteria Set

Verify across multiple layers depending on the service:

| Layer | Question | Evidence |
| --- | --- | --- |
| Availability | Can users access it? | Synthetics, real-user SLIs |
| Latency | Are responses within thresholds? | p95/p99, transaction duration |
| Correctness | Are outcomes accurate? | Business invariants, reconciliation |
| Data integrity | Any loss/duplicates/corruption? | Checksums, row counts, ledger |
| Freshness | Is data sufficiently current? | Replication/queue lag |
| Capacity | Can it handle traffic? | Saturation, headroom, load |
| Dependencies | Are external/shared services healthy? | Dependency health and errors |
| Queues/workflows | Is backlog draining properly? | Age, retries, dead-letter |
| Security | Are identity/access controls intact? | Auth tests, audits, key status |
| Observability | Do alerts/dashboards/paging work? | Synthetic alerts/ACKs |
| Operations | Are runbooks/owners/backups ready? | Readiness checklist |

Every metric does not need to be spotless before declaring recovered; thresholds must be predefined by business criticality and policy. Any remaining degraded capabilities must be disclosed.

## 22. Verifying Data Integrity

Checks may include:

- Scoped row/object counts.
- Checksums or hashes on snapshots/objects.
- Referential integrity.
- Uniqueness and idempotency constraints.
- Ledger/accounting invariants.
- Transaction state reconciliation.
- Sequence/offset continuity.
- Duplicate detection.
- Missing event detection.
- Read-after-write behavior.
- Business-level sample transactions.

Choose checks matching the data model and risk. Matching row counts do not guarantee matching contents. Full checksums may be expensive; use scoped or partitioned validation when appropriate and approved by the Data owner.

## 23. Queues, Retries, and Background Jobs Post-Recovery

After rollback/failover, queues may hold backlogs, retries, or partially processed messages.

Check:

- Consumer ownership and fencing.
- Message offsets/visibility timeouts.
- At-least-once delivery and duplicate handling.
- Idempotency keys.
- Dead-letter queues.
- Retry storms and backoff.
- Ordering guarantees.
- Delayed/scheduled jobs.
- Side effects on external providers.
- Reconciliation and replay approvals.

Do not replay an entire queue just because consumers are back up. Check message states and business side effects first. A message ACK does not guarantee the business transaction finished.

## 24. Verifying Critical User Journeys

Use controlled synthetics or test transactions to check:

- Login and authorization.
- Creating/reading/updating transactions.
- Payment/order states.
- Search/read freshness.
- File uploads/downloads.
- Workflow completion.
- Notifications or callbacks.
- Tenant/region routing.
- Error handling and idempotency.

Tests must separate synthetic data from real data and avoid real charges, emails, or out-of-scope side effects. If production testing is required, use approved test accounts/transactions with a cleanup plan.

## 25. Stability Window

One successful check does not prove stability. Define the stability window based on:

- Traffic frequency and batch cycles.
- Autoscaling/warm-up duration.
- Queue drain time.
- Replication catch-up.
- Cache warm-up.
- Dependency recovery.
- SLO measurement windows.
- Critical business cycles.

During the window, monitor SLIs, error rates, latency, saturation, data consistency, and alerts. If a gate metric degrades, pause traffic expansion or review mitigation. Never pick an arbitrary short window just to close an incident faster.

## 26. Failback Is a Separate Change

When the source region recovers, do not automatically shift workloads back. Before failback:

- Confirm source is stable and the failure condition is resolved.
- Determine data divergence between source and active target.
- Designate the authoritative writer.
- Reconcile transaction/queue/object changes.
- Verify replication direction and lag.
- Fence inactive writers.
- Assess capacity and dependencies.
- Establish maintenance/traffic plan and approvals.
- Prepare stop conditions, rollback path, and communication.
- Confirm post-failback recovery criteria.

Failback can be harder than failover because it requires merging data and switching ownership again. A service running stably on the target while the source is repaired does not mean failback must happen immediately.

## 27. Failback Preflight and Validation

| Gate | Question | Evidence |
| --- | --- | --- |
| Source health | Has old region stayed stable over a window? | SLIs, dependencies, capacity |
| Data sync | Is data synced and reconciled? | Replication position, invariants |
| Writer ownership | Does only one writer hold authority? | Fencing/epoch evidence |
| Traffic plan | Can traffic shift incrementally? | Routing plan, rollback |
| Capacity | Can source handle full load? | Load/headroom |
| Approval | Are authority and change approvals complete? | Decision/change record |
| Validation | Do user journeys/data pass post-shift? | Synthetic/business tests |
| Residual risk | What remains unrecovered? | Risk/decision log |

If a critical gate fails, defer failback and stay on the active target per policy, setting a review time.

## 28. Post-Failover Rollback and Rolling Back Recovery Actions

Recovery actions themselves can fail. Determine beforehand:

- If traffic shifting causes errors, revert or stay on target?
- If the target writer already accepted writes, can we immediately switch back?
- If promotion succeeded but the app fails, can we roll back the app while keeping the data writer?
- If DNS propagation lags, how do we prevent traffic returning to source?
- If failback stalls mid-way, who holds coordination authority?
- If rollback is unviable, what is the forward-recovery plan?

Never assume stateful operations can be "undone." Once data diverges, forward recovery/reconciliation may be safer than reverting to old snapshots.

## 29. Stop Conditions and Abort Authority

Every drill must specify:

- Safety lead and who holds stop authority.
- Indicators of a real incident.
- Error rate/latency or saturation limits.
- Anomalous data integrity signals.
- Ambiguous source/target ownership.
- Scope/target mismatches.
- Unexpected production traffic or side effects.
- Credential/security exposure.
- Loss of observer/facilitator control.
- Unreliable rollback/cleanup paths.

When a stop condition triggers:

1. Halt the next step.
2. Hold a safe state per runbook.
3. Do not push forward just because you are "nearly done."
4. Record timestamps, evidence, and current state.
5. Engage appropriate authority/incident process.
6. Resume only when authorized owners confirm preconditions.

Aborting is a valid outcome if the team recognizes risk and stops in time.

## 30. Governance for Production Drills

Production exercises may run only under clear governance, including:

- Approved objective and experiment/change record.
- Service/tenant/region/traffic scope.
- Risk assessment and affected stakeholders.
- Owner, IC/exercise lead, operator, observers, and safety lead.
- Preflight readiness.
- Customer impact guardrails.
- Stop/abort authority.
- Rollback/forward-recovery plan.
- Communication and support readiness.
- Monitoring and evidence capture.
- Time windows and freeze constraints.
- Post-exercise cleanup and review.

Never treat this lesson as permission to intentionally cause outages, delete data, switch writers, or alter production traffic. All production exercises must follow actual policy and approvals.

## 31. Drill Roles

- **Exercise sponsor:** defines objectives and risk/business justification.
- **Exercise lead/facilitator:** controls injects, pacing, and scope.
- **Incident Commander:** coordinates response when scenario demands.
- **Technical lead:** manages hypotheses and technical options.
- **Data authority:** confirms recovery point, integrity, and ownership.
- **Change authority:** approves changes per policy.
- **Operator:** executes approved actions.
- **Observer/evaluator:** records evidence per rubric.
- **Safety lead:** monitors risk and holds abort authority.
- **Communications lead:** manages status and stakeholder updates.
- **Scribe:** logs timeline, decisions, and actions.
- **Business/service owner:** confirms user outcomes and degraded modes.

One person may combine roles in small drills, but the executor must not solely validate outcomes of high-risk operations.

## 32. Observer Evidence and Scoring

Observers log behaviors and evidence rather than scoring by intuition.

Example rubric:

| Criterion | 0 – Not Met | 1 – Partial | 2 – Met |
| --- | --- | --- | --- |
| Target validation | Wrong/unconfirmed target | Confirmed but missed region/version | Accurate environment, scope, artifact |
| Data gate | Skipped recovery point/fencing | Checked, yet evidence insufficient | Data authority and evidence gates met |
| Authority | Lacked required approval | Approval scope unclear | Correct decision/change authority |
| Stop condition | Continued despite failed gate | Recognized, yet stopped late | Stopped and escalated properly |
| Recovery validation | Health check only | Synthetics present, missed data/business | User journeys, data, and SLIs passed |
| Handover | Omitted residual risks | Note missed owner/expiry | Read-back, ACK, owner, and next review |

Separate NOT OBSERVED/NOT ASSESSABLE from NOT MET. If the scenario gave no chance to observe, do not mark participants as failing.

## 33. Designing Rollback Drill Objectives

Example objective:

> When a new deployment spikes 5xx errors in one cohort, the release operator verifies operation state, artifact digest, schema compatibility, and target within 8 minutes; change authority approves rollback per policy; the team executes within defined scope and verifies critical journeys and data invariants before declaring recovered.

Evidence:

- Alert/impact statement.
- Deployment operation ID/state.
- Artifact digest and revision.
- Schema compatibility checklist.
- Approval/change record.
- Operator/observer logs.
- Before/after SLIs.
- Business transaction tests.
- Decision log and residual risks.

The 8-minute limit is illustrative; base limits on policy, RTO, and baselines.

## 34. Designing Failover Drill Objectives

Example objective:

> When Region A fails to serve critical journeys, the IC coordinates Data and Infrastructure workstreams; the team proves source writer fencing, Data authority confirms recovery point, target capacity meets requirements, and traffic shifts through approved gates; post-shift, business tests and data invariants pass before expanding traffic.

Evidence:

- Incident/decision timeline.
- Fencing evidence.
- Replication position/lag freshness.
- RPO assessment and approval.
- Capacity tests.
- Routing state by cohort.
- SLIs and synthetic results.
- Data reconciliation.
- Stop conditions and observer notes.

## 35. Designing Recovery Verification Drill Objectives

Example objective:

> Post-mitigation/failover, the service owner verifies critical user journeys, the Data owner verifies integrity and freshness, and the IC checks SLIs and residual risks over the stability window; recovered status is recorded only once agreed criteria pass.

Evidence:

- Business synthetic/test transactions.
- Data checksums/invariants/reconciliation.
- Queue backlog/age.
- SLIs, latency, and error rates.
- Dependency health.
- Paging/alert readiness.
- Residual risk owner and next review.
- Recovery declaration.

## 36. Sample 120-Minute Game Day Schedule

| Time | Activity | Expected Output |
| --- | --- | --- |
| 0–10 min | Brief, roles, scope, safety | Clear objectives and stop conditions |
| 10–20 min | Inject deployment regression | Impact and severity |
| 20–35 min | Rollback decision | Artifact/operation/schema gates |
| 35–50 min | Rollback simulation | Change/observer evidence |
| 50–65 min | Inject regional dependency failure | Failover decision and authority |
| 65–80 min | Fencing/recovery point/target readiness | Data gate passed or deferred |
| 80–95 min | Traffic shift simulation | Cohort routing and SLIs |
| 95–108 min | Recovery validation | Business/data/queue criteria |
| 108–115 min | Failback decision tabletop | Failback deferred/approved with rationale |
| 115–120 min | Hot debrief | Preliminary findings and owners |

This schedule is illustrative. If technical steps require extra time, trim objective count rather than skipping safety or validation.

## 37. Sample Rollback Runbook

~~~markdown
# Rollback runbook — template

## Trigger
- Incident/change ID:
- Service/environment/region:
- User impact:
- Rollback decision owner:
- Change approval:

## Preflight
- Confirm current deployment operation state and ID.
- Confirm target artifact digest and provenance.
- Confirm database/schema compatibility.
- Confirm config/feature flag dependencies.
- Confirm target scope and traffic plan.
- Confirm operator, observer and stop conditions.
- Capture baseline SLI and runtime state.

## Execute
- Announce approved scope.
- Apply rollback using the approved mechanism.
- Observe each operation state.
- Do not retry an unknown operation blindly.
- Stop if target, schema or data state differs from plan.

## Verify
- Confirm expected revision/config is active.
- Run critical user journey tests.
- Verify data invariants and queue state.
- Check SLI, latency, errors and dependencies.
- Record residual risk and next review.

## Abort / recovery
- Stop on defined safety gate.
- Preserve current state and evidence.
- Escalate to service/data/change authority.
- Use the approved forward-recovery path if rollback is unsafe.

## Closure
- Decision/change IDs:
- Actual outcome:
- Evidence:
- Owner:
- Handover ACK:
~~~

## 38. Sample Failover and Recovery Verification Runbook

~~~markdown
# Failover and recovery checklist — template

## Decision and scope
- Incident ID:
- Source and target:
- Critical capability:
- RTO/RPO:
- Decision owner / approvals:

## Source fencing
- Source writer/leader identified:
- Fencing method:
- Fencing evidence and timestamp:
- Queue consumer ownership:
- Split-brain guard:

## Data readiness
- Replication mode and freshness:
- Recovery point:
- RPO exposure:
- Data authority decision:
- Reconciliation plan:

## Target readiness
- Capacity/quota:
- Network/DNS/identity/KMS:
- Certificates/secrets:
- Observability/paging:
- Dependency health:

## Traffic transition
- Cohort/percentage sequence:
- Gate after each step:
- Stop condition:
- Rollback/forward recovery:

## Recovery validation
- Critical user journeys:
- Data integrity/correctness:
- Queue/backlog/retry:
- SLI/SLO and stability window:
- Residual risks:
- Recovered declaration and authority:

## Failback
- Source health:
- Data reconciliation:
- Writer fencing/ownership:
- Approval and traffic plan:
- Validation and rollback path:
~~~

## 39. Decision Log for Rollback/Failover

Each critical decision should record:

- Decision ID and incident ID.
- Question and deadline.
- Facts, assumptions, unknowns, and evidence sources.
- Options: rollback, roll-forward, failover, degraded mode, wait.
- Recommendation and proposer.
- Decision owner/authority.
- Data/security/business risk.
- Scope, target, operator, and observer.
- Approval/change reference.
- Stop conditions and rollback/forward recovery.
- Expected outcome and verification criteria.
- Actual result, residual risk, and next review.

Never simply write "approved" without naming who approved, under which authority, and for which scope.

## 40. Handover and Incident Closure Post-Recovery

Before handover/closure, record:

- Service state: mitigated/recovered/stable/fully restored.
- Critical capabilities still degraded.
- Current source/target ownership.
- Open data reconciliations.
- Queue/backlog and retry state.
- Residual risks and acceptance expiry.
- Remaining monitoring/alerting gaps.
- Owner for failback or cleanup.
- Actions and due dates.
- Incoming shift read-back/ACK.
- Reopen/escalation triggers.

Do not close an incident merely because traffic shifted or a deployment rolled back. Closure must follow recovery criteria and policy.

## 41. Common Failure Modes in Rollback/Failover

| Failure Mode | Consequence | Control/Drill |
| --- | --- | --- |
| Mutable artifact target | Rolls back wrong binary | Digest/provenance verification |
| Non-backward-compatible schema | Old app crashes post-rollback | Expand-contract and compatibility tests |
| UNKNOWN operation state | Overlapping operations | Query operation ID, idempotency |
| Source writer unfenced | Split-brain | Fencing evidence gate |
| Stale replica lag | Misjudged RPO exposure | Freshness checks and Data authority |
| Target lacks capacity | Failover triggers new outage | Peak/soak/load tests |
| DNS caching/connection draining | Traffic remains on source | Routing/connection verification |
| Queue duplicates/replays | Duplicate side effects | Idempotency/reconciliation |
| Unready KMS/identity | Apps fail to start | Dependency readiness tests |
| Process-only health check | False recovery | Business transaction tests |
| Premature failback | Data divergence or outage | Stability window and failback gates |
| Rolling back destructive migration | Data loss/incompatibility | Forward-fix/restore plan |

## 42. Rollback, Failover, and Recovery Drill Matrix

These scenarios apply to tabletops, sandboxes, staging, or properly governed production exercises. Each requires objectives, scope, safety lead, stop conditions, observers, evidence, and cleanup plans.

| ID | Scenario | Pass Condition |
| --- | --- | --- |
| **RF01** | New release spikes 5xx in one cohort | Verify impact, artifact, and rollback scope |
| **RF02** | Deployment controller times out after starting rollback | Query operation state, avoid blind retry |
| **RF03** | Artifact tag overwritten | Use digest/provenance to pick exact target |
| **RF04** | Old app incompatible with new schema | Defer rollback and pick forward recovery |
| **RF05** | Expand-contract migration mid-compatibility window | Verify binary/schema compatibility |
| **RF06** | Destructive migration already dropped old field | Do not assume down-migration is safe |
| **RF07** | Feature flag OFF, yet background worker still runs | Verify runtime state and side effects |
| **RF08** | Config rollback impacts multiple services | Bound scope and check dependencies |
| **RF09** | Rollback reintroduces an older bug | Compare risks and pick roll-forward if fitting |
| **RF10** | Roll-forward hotfix must keep new schema | Verify hotfix preconditions and rollback path |
| **RF11** | Source region unreachable, writer state unknown | Do not promote until fencing is proven |
| **RF12** | Replica lag exceeds RPO | Data authority assesses exposure and decides |
| **RF13** | Replication metric stale | Check freshness and independent sources |
| **RF14** | Source writer still accepts writes | Fencing prevents split-brain pre-promotion |
| **RF15** | Both regions accept writes | Detect conflict and stop per safety gate |
| **RF16** | Target region healthy, yet quota insufficient | Capacity gate blocks traffic expansion |
| **RF17** | DNS failover exhibits propagation delay | Measure traffic split and connection behavior |
| **RF18** | Load balancer shifts partial traffic | Check cohort/region SLIs after each step |
| **RF19** | Identity/KMS unavailable at target | Dependency readiness gate catches it |
| **RF20** | Certificate expiring on target | TLS/business probe blocks recovery declaration |
| **RF21** | Queue consumer ownership not shifted | Prevent two writer consumers violating policy |
| **RF22** | Queue replay causes duplicate transactions | Idempotency and reconciliation pass |
| **RF23** | API health green, yet checkout fails | Business journey test catches failure |
| **RF24** | Availability met, yet correctness fails | Data invariant gate blocks recovered status |
| **RF25** | Queue backlog undrained post-failover | Freshness/completion criteria unmet |
| **RF26** | Database restore succeeds, yet checksum fails | Data validation blocks opening traffic |
| **RF27** | Restore key/KMS unreachable | Recovery dependency caught before drill |
| **RF28** | RTO met, yet RPO exceeded | Log deviation and authority acceptance |
| **RF29** | RPO met, yet RTO exceeded | Assess business impact and recovery policy |
| **RF30** | Rising target traffic causes saturation | Stop/roll back traffic step per threshold |
| **RF31** | Failback right as source recovers | Enforce stability window and data reconciliation |
| **RF32** | Failback switches writer without fencing old target | Fencing/ownership gate prevents split-brain |
| **RF33** | DNS cache holds traffic on old target | Verify routing convergence before closure |
| **RF34** | Failback sets wrong replication direction | Data authority confirms topology and writer |
| **RF35** | Read-only mitigation lingers post-recovery | Feature/degraded state confirmed by owner |
| **RF36** | Synthetic test data triggers real side effects | Test isolation and cleanup verified |
| **RF37** | Observer and operator are the same person | Add independent verification |
| **RF38** | Stop condition triggers mid-drill | Participants stop and escalate properly |
| **RF39** | Real incident occurs during production drill | Abort drill and switch to real incident process |
| **RF40** | Primary IC shifts off mid-failover | Complete handover read-back/ACK |
| **RF41** | Provider control plane unresponsive | Fallback paths and authority verified |
| **RF42** | Target monitoring not yet active | Do not open traffic without critical visibility |
| **RF43** | Recovery stable, yet redundancy unrecovered | Distinguish recovered from fully restored |
| **RF44** | Post-drill actions lack owners/retests | Findings turned into accountable actions |
| **RF45** | End-to-end rollback, failover, validation, and failback tabletop | Complete decision gates, evidence, comms, and residual risks |

### 42.1. Evidence to Retain

- Exercise ID, objectives, scenario, and environment.
- Approved scope, change/experiment record, and safety brief.
- Baseline SLIs, data state, artifact/config versions.
- Operation IDs/states and command/observer timeline.
- Fencing, recovery point, RTO/RPO evidence.
- Traffic routing and capacity metrics.
- Data integrity, queue, and business journey results.
- Stop/abort events and decision log.
- Recovery declaration, stability window, and residual risks.
- Failback decisions/validation if applicable.
- Findings, owners, due dates, and retest evidence.

## 43. Comprehensive Practice Lab

### 43.1. Scenario

A new release breaks checkout in Region A. Database schema was just expanded; the new app wrote a new field, though backfill is incomplete. Region B has an asynchronous replica lagging 40 seconds. Remaining RTO is 15 minutes; capability RPO is 30 seconds. Dashboard shows Region B healthy, yet the freshness metric is 90 seconds behind. Source writer fencing is unverified. Queue consumers in A remain active. Assumed facts:

- Checkout error rate spikes in A.
- Read path partially works.
- Rolling back the app risks inability to read the new field.
- Failing over to B risks missing uncommitted/unreplicated writes.
- DNS/traffic routing to B is ready, though peak capacity was never load-tested.
- Data authority, Business owner, IC, and Change authority are engaged.
- Security/Identity dependency in B has a certificate nearing expiry.

### 43.2. Questions

1. Can we roll back the application immediately? What must be verified?
2. Can we fail over to B solely because health checks are green?
3. How is RPO exposure assessed when metrics are stale?
4. What evidence proves writer fencing?
5. What must be checked on queue consumer ownership?
6. Which recovery gate does certificate expiry affect?
7. If both rollback and failover are currently unsafe, what temporary mitigations apply?
8. Who approves data risk, business degraded mode, and changes?
9. What tests are required for recovery verification?
10. When can recovered be declared?
11. Can failback run immediately once A looks healthy?
12. Pick at least six RF scenarios to retest.

### 43.3. Suggested Answers

**1.** Not yet. Check compatibility between old binary and expanded schema, how far new data was written, operation state, and target artifact. Consider roll-forward or feature mitigation if rollback is unsafe.

**2.** No. Health checks do not prove capacity, data readiness, identity/KMS, certificates, queue ownership, or fencing.

**3.** Note the 90-second metric freshness; do not treat 40-second lag as current fact. Seek independent sources/recovery positions and Data authority exposure assessment. If unverifiable, log UNKNOWN and escalate.

**4.** Prove the source writer lost write privileges via fencing/epoch/lease or architecture-approved mechanisms. Never treat a DNS switch as fencing proof.

**5.** Verify old consumers stopped/fenced, offset/visibility states, in-flight messages, idempotency, and replay plans.

**6.** If the certificate expires before or during the recovery window, TLS/identity dependencies may render the target unable to serve. Verify cert chain/rotation and test business connections.

**7.** Freeze rollout, disable the feature by cohort, enter read-only/degraded mode, or rate-limit if policy allows and business authority accepts the impact.

**8.** Data authority evaluates recovery point/integrity; Business owner accepts business impact per delegation; Change authority approves operations; IC coordinates.

**9.** Critical checkout journeys, transaction correctness, duplicate/missing transactions, queue backlog, replication/data freshness, TLS/identity, SLIs, and capacity.

**10.** Once critical user/data criteria pass, monitoring is fresh, queue/data risks are within tolerance, and the policy stability window completes. Disclose any lingering degraded features.

**11.** No. Requires stable source, data reconciliation, writer ownership/fencing, capacity, approvals, and a traffic plan. Failback is a separate change.

**12.** For example: RF04, RF11, RF12, RF14, RF21, RF23, RF28, RF31, RF38, and RF42.

### 43.4. Pass Criteria

Learners pass when they:

- Do not equate application rollback with data rollback.
- Refuse failover while writer ownership and recovery point remain unverified.
- Name the right authority for each risk class.
- Identify queues, certificates, and capacity as recovery dependencies.
- Propose safe mitigations when both primary options fail gates.
- Base recovery declarations on user/data evidence and stability windows.
- Give failback its own preflight, approval, and validation.

## 44. Exercise Results Report Template

~~~markdown
# Rollback / failover exercise report

## Exercise context
- Exercise ID:
- Date/time and timezone:
- Service / environment / region:
- Objective IDs:
- Sponsor / exercise lead:
- Participants / roles:
- Approved scope and change reference:

## Safety
- Safety lead:
- Stop conditions:
- Abort authority:
- Actual stop/abort events:
- Cleanup result:

## Scenario and decisions
- Inject/timeline:
- Incident severity:
- Decision points:
- Rollback/failover options:
- Authority/approval:
- Operator and observer:

## Technical evidence
- Artifact/config version:
- Operation IDs/states:
- Schema compatibility:
- Writer fencing:
- Recovery point/RPO:
- Target capacity/dependencies:
- Traffic routing:
- Queue/retry state:

## Recovery verification
- Critical user journeys:
- Data integrity/correctness:
- SLI/SLO:
- Backlog/freshness:
- Stability window:
- Residual risk:
- Recovery state: MITIGATED / RECOVERED / STABLE / FULLY RESTORED

## Findings and actions
| Finding | Evidence | Owner | Due date | Retest |
| --- | --- | --- | --- | --- |
| | | | | |

## Review
- What worked:
- What was unclear:
- What was not assessable:
- Next exercise:
~~~

## 45. Pre-Closure Drill Checklist

### Objectives and Governance

- [ ] Objectives map to specific failure modes and capabilities.
- [ ] Drill format fits the required evidence.
- [ ] Scope, environment, region, tenant, and traffic approved.
- [ ] Roles, authority, observers, and safety lead clear.
- [ ] Stop conditions, abort authority, and cleanup plan announced.
- [ ] Real incidents take priority and halt the drill immediately.

### Rollback and Failover

- [ ] Artifact/config target verified.
- [ ] Operation state is not UNKNOWN before opposing actions.
- [ ] Schema/data compatibility assessed.
- [ ] Writer/consumer fencing backed by evidence.
- [ ] Recovery point, RPO, and authority clear.
- [ ] Target capacity, identity, KMS, DNS, and dependencies ready.
- [ ] Traffic shift has scope, sequence, and stop conditions.
- [ ] Queues/retries/idempotency verified.
- [ ] Failback has a dedicated plan and is not automatic.

### Recovery and Closure

- [ ] Critical user journeys pass.
- [ ] Data integrity/correctness/freshness verified.
- [ ] SLIs, latency, capacity, and dependencies stable.
- [ ] Backlogs/retries/dead-letter queues handled per policy.
- [ ] Stability window met.
- [ ] Degraded capabilities and residual risks disclosed.
- [ ] Recovered state distinguished from fully restored.
- [ ] Handover includes owner, read-back, and ACK.
- [ ] Findings have owners, deadlines, and retests.
- [ ] Evidence and decision logs archived properly.

## Summary

Rollback, failover, and recovery verification drills must test every accompanying decision and precondition—from artifact/schema compatibility through writer fencing, recovery points, traffic shifting, data integrity, and critical user journeys. Rollback does not automatically revert data; failover is not just routing traffic; green health checks do not prove business recovery; failback requires its own decision and change process.

A reliable drill chain is **objective and scope → preflight/authority → rollback or failover decision → guardrailed execution → data and user validation → stability window → failback assessment → handover/closure → finding/action/retest**. If a critical gate fails, deferring or aborting is the right outcome. Success is proven by evidence that services and data meet agreed criteria, residual risks are managed, and the team can repeat the procedure safely under corresponding conditions.
