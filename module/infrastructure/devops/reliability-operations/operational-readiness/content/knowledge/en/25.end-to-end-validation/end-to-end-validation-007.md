# Rehearsing Deployment, Rollback, Data Recovery, and Failover

A service with an automated deployment pipeline, fresh backups, and a standby region is still not guaranteed to be production-ready. Pipelines may deploy yet fail to roll back once schemas change; backups may exist yet fail to restore within target times; replicas may promote with inconsistent data; traffic may shift to another region where credentials, queues, or capacity are unready. These capabilities are proven only when teams conduct controlled rehearsals and verify outcomes at both system and business-journey levels.

Rehearsing deployment, rollback, data recovery, and failover is an end-to-end validation exercise covering critical change and recovery paths before promoting a service to production. Rehearsals must define objectives, scope, safety preconditions, accountable individuals, success criteria, required evidence, and abort triggers. They must cover both technical recovery—healthy pods, databases, and regions—and business recovery—users completing transactions, accurate data, and drained backlogs.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, this is a core part of holistic pre-handoff validation. The module assesses operational readiness across ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response; therefore rehearsals must prove operations teams can deploy safely, recognize when to roll back, restore data within RTO/RPO, and shift traffic across failure domains while preserving business journeys. Operational Readiness Review (ORR) relies on rehearsal outcomes, timelines, metrics, data validation, and owned action items.

## 1. Objectives and Scope of End-to-End Rehearsals

### 1.1. Four Capabilities to Validate

| Capability | Question to Answer | Typical Evidence |
|---|---|---|
| Deployment | Can the right version deploy to the right environment via approved processes? | Release records, artifacts/versions, rollout status, health, and business SLIs |
| Rollback/roll-forward | Can rollouts halt and return to a safe state if a change causes errors? | Triggers, decision logs, rollback outcomes, compatibility, and post-checks |
| Data recovery | Can data restore to an appropriate recovery point and verify integrity? | Backup/PITR restores, RPO measurements, reconciliation, and business invariants |
| Failover/failback | Can the service move to a backup failure domain and return safely? | Traffic routing, fencing, replication, capacity, journey checks, and failback evidence |

These capabilities are tightly coupled yet non-interchangeable. Application rollbacks do not undo mutated data; database restores do not automatically shift traffic; regional failovers do not prove safe failback without overwriting newer writes.

### 1.2. Distinguishing Isolated Tests from End-to-End Rehearsals

Testing a single restore script or rollback command checks only a fragment. End-to-end rehearsals exercise the real workflow: on-call receives signals, opens incident/change records, verifies permissions, executes runbook steps, watches telemetry, verifies outcomes, updates stakeholders, and hands off exceptions.

Rehearsals may be bounded to staging or sandboxes when production exercises are unsuitable. However, the environment must be close enough in architecture, representative data, permissions, tooling, and failure modes for results to hold meaning. Every difference from production must be documented.

### 1.3. Defining Measurable Objectives

Before rehearsing, specify concrete targets such as:

- Deploy a new version via canary, halt rollout when error budget burn crosses threshold, and complete rollback within target duration.
- Restore database from backup/PITR within required RPO, checking schemas, row counts, and business invariants.
- Fail over to the backup region, restore critical journeys within RTO, keep data consistent, and prevent split-brain.
- Fail back to the primary region after stabilization without losing newer writes or creating duplicate side effects.

Avoid vague goals like "confirm DR works." Objectives must name start conditions, end conditions, measurements, and confirming owners.

### 1.4. Choosing Scope and Bounding Blast Radius

Identify in-scope services, environments, regions, tenants, datasets, dependencies, and traffic classes. Explicitly mark out-of-bounds components. For production drills, choose small scopes with approved guardrails, monitors, and stop conditions. Never run destructive actions against live data merely to prove a runbook.

## 2. Preparing the Plan and Safety Conditions

### 2.1. Defining Owners and Roles

A rehearsal needs:

- **Exercise Lead:** coordinates objectives, timeline, scope, and abort decisions.
- **Service Owner:** confirms business journeys, SLIs/SLOs, and risk tolerance.
- **Technical/Operations Lead:** drives deployment, rollback, restore, or failover steps.
- **Data Owner/DBA:** confirms recovery points, sources of truth, consistency, and reconciliation.
- **Platform/Network Owner:** coordinates infrastructure, routing, DNS, identity, and capacity.
- **Incident Commander/Change Coordinator:** coordinates when drills link to major incidents or changes.
- **Observer/Scribe:** captures timelines, evidence, deviations, and decisions.
- **Communications Lead:** updates participants and stakeholders per plan.

One person may fill multiple roles in small drills, but responsibilities and backups must be clear. Observers should not simultaneously be the sole operator executing every command.

### 2.2. Preconditions

Before starting, confirm:

- Valid change/exercise records and approvals.
- Correct runbook, artifact, script, and config versions.
- Accessible backups, snapshots, replication, and recovery credentials.
- Operational monitoring, alerting, logging, tracing, and audit pipelines.
- Properly scoped, time-bound operator permissions and backup approvers.
- Ready capacity, quotas, networks, certificates, and dependencies.
- Communication channels, escalation paths, and abort authority.
- No conflicting incidents or changes altering assumptions.
- Recovery plan for the exercise environment itself if the drill fails.

If critical preconditions fail, postpone or narrow the drill. Never push forward merely because a drill sits on the calendar.

### 2.3. Guardrails and Stop Conditions

Define stop triggers beforehand, such as:

- User-facing error rates or latencies crossing agreed limits.
- SLI/SLO burn rates exceeding thresholds.
- Replication lag or estimated data loss exceeding RPO.
- Signs of split-brain, dual writers, or traffic hitting both failure domains.
- Abnormal spikes in queue backlogs, DLQs, or duplicate side effects.
- Loss of audit/monitoring visibility over actions.
- Actual scope exceeding approved bounds.
- Accountable owners unable to confirm data state or rollback safety.

Stop conditions must be measurable and tied to an abort authority. Upon stopping, document current state, committed actions, and safe next steps.

### 2.4. Distinguishing Game Days, Tabletop, and Live Exercises

- **Tabletop:** simulates scenarios via scripts and staged evidence; suited for testing roles, decisions, and communication.
- **Game day:** injects controlled faults or changes in a representative environment to observe reactions.
- **Live recovery exercise:** runs partial or full restore/failover procedures in live or near-production environments under strict guardrails.

Select formats by risk and objective. Tabletops do not prove actual restore speeds; live exercises do not automatically prove participants understand roles and communication. Formats can be combined.

## 3. Setting Success Criteria and RTO/RPO

### 3.1. Component-Level and Journey-Level RTO

RTO (Recovery Time Objective) is the target duration to restore a service or function to a defined state. Specify:

- Clock start: detection, incident declaration, or outage onset.
- Completion condition: component healthy, traffic serving, or business journey completed.
- Scope: single component, region, or full journey.
- Stability window required before declaring recovery.

Distinguish technical restore time, traffic restore time, journey restore time, and backlog/data recovery time. A healthy API does not mean backlogs drained or users received accurate outcomes.

### 3.2. RPO and Actual Recovery Point

RPO (Recovery Point Objective) sets maximum tolerable data loss, usually expressed as time. Rehearsals must measure the actual recovery point: the timestamp of the last verifiable transaction/event after restore or failover.

Never merely log "backup succeeded." Prove backups restore, data is complete, transaction logs/PITR apply cleanly, and external events/side effects reconcile.

### 3.3. Business Criteria

Each drill needs at least one representative business journey specifying:

- Trigger and completion conditions.
- Business keys/correlation references for tracking.
- Valid intermediate states.
- Preserved data invariants.
- Deadlines or target completion times.
- Partial/degraded recovery conditions if applicable.

For an ordering journey, verify order creation, inventory reservation, deterministic payment state, and emitted fulfillment events. HTTP 200 or pod readiness is not a completion criterion.

### 3.4. Measurement Criteria Table

| Metric | Measurement Method | Sample Criteria to Customize |
|---|---|---|
| Deployment duration | Rollout start to validation completion | Within approved change window |
| Rollback duration | Rollback decision to safe state | Within rollback target |
| RTO | Outage/declaration mark to completion condition | Meets agreed RTO |
| RPO | Gap between recovery point and incident time | Within RPO |
| Journey completion rate | Valid completed journeys / eligible journeys | Returns to SLO or approved degraded target |
| Data mismatch | Unmatched records/invariants post-restore/failover | Zero uncategorized/unowned mismatches |
| Backlog drain time | Processing resume to backlog returning within threshold | Meets deadline and capacity targets |
| Failback stability | SLIs after returning to primary failure domain | Remains stable throughout verification window |

Concrete figures must derive from service business impact, SLOs, capacity, and policies; never treat illustrative article examples as default commitments.

## 4. Rehearsing Safe Deployment

### 4.1. Checking Artifacts and Release Provenance

Before rollout, verify artifact/version, source revision, build provenance, image digest, config, migrations, and approvals. Ensure the exact tested artifact deploys unchanged post-approval.

Record:

- Current and target versions.
- Artifact digests or immutable references.
- Config/feature flag versions.
- Database/schema compatibility requirements.
- Deployment window and accountable owners.
- Pre-rollout health, SLIs, and business validation.

### 4.2. Choosing a Deployment Strategy

| Strategy | How It Works | What to Rehearse |
|---|---|---|
| Rolling | Replaces instances in batches | Capacity under mixed versions, readiness, and rollback |
| Blue-green | Provisions new environment then shifts traffic | Data/schema compatibility, routing, and retaining old environment |
| Canary | Opens small traffic slice before expanding | Representative cohort selection, thresholds, and auto-halt |
| Feature flag | Deploys code while toggling features by group | Flag ownership, dependencies, and behavior if flag service fails |
| Region/zone rollout | Deploys one failure domain at a time | Isolation, traffic distribution, and remaining capacity |

No single strategy fits every service. Choose based on architecture, statefulness, data, compatibility, and blast radius.

### 4.3. Pre- and During-Rollout Checks

Prior to deploy, confirm baseline SLIs/SLOs, error budgets, capacity, dependency health, queue age, and database replication. During rollout, monitor:

- Error rates and latencies by version/cohort.
- Readiness, restarts, saturation, and resource pressure.
- Database connections, locks, replication lag, and migration status.
- Queue publish/consume rates, retries, and DLQs.
- Business journey completion and invariants.
- Provider errors and external dependency latencies.

A release can show healthy new instances while corrupting data or raising downstream errors. Validation must traverse representative journeys.

### 4.4. Mixed-Version Compatibility

During rolling or blue-green deployments, old and new versions run concurrently. Check schema, event, API, and cache compatibility across versions. Prefer expand-and-contract for breaking-risk schema changes:

1. Expand schema to support both old and new formats.
2. Deploy compatible consumers/readers.
3. Shift producers/writers in phases.
4. Verify data and telemetry.
5. Remove legacy formats only after zero consumers depend on them.

If migrations are incompatible, rolling back the application may be unsafe. Deployment plans must identify points of no return.

### 4.5. Go/No-Go and Traffic Expansion

Set go/no-go criteria before rollout. Canaries expand only when errors/latencies, saturation, and business SLIs stay within thresholds. If metrics are missing or monitoring fails, never treat "no visible errors" as proof of success.

## 5. Rehearsing Rollback and Roll-Forward

### 5.1. When to Roll Back

Rollback fits when a new version introduces regressions and the previous state remains compatible with current data/configs. Triggers must be explicit, such as:

- Error rate exceeding thresholds for a defined duration.
- Dropping critical journey completion.
- Latency or saturation breaching limits.
- Confirmed correctness or security defects.
- Canary failing criteria across defined observation windows.

Do not wait for full root cause if impact is rising and rollback is an approved safe action.

### 5.2. Rollback Is Not Always Possible

Rollback can be dangerous if:

- New schemas wrote data unintelligible to old versions.
- New events were published to legacy consumers.
- Data migrations irreversibly dropped or transformed data.
- Old credentials/certificates were revoked.
- External side effects already occurred.
- New configs are required by current state or altered semantics.

Plans must mark points of no return and define handling once crossed.

### 5.3. Roll-Forward

Roll-forward deploys a new fix to reach a safe state when rollback is impossible or riskier. It requires reviews, fast tests, appropriate approvals, canaries, and stop criteria. Never use an active incident to bypass controls during roll-forward.

### 5.4. Rollback Rehearsal

A rollback drill should verify:

1. Alerts or criteria detecting the regression.
2. Authorized decision-makers and executors.
3. Availability and exact identification of prior artifact/config versions.
4. Schema/event compatibility for the target rollback version.
5. Safe ordering of traffic shifts.
6. Post-rollback checks on health, SLIs, and business journeys.
7. Queue/backlog and side-effect handling.
8. Recorded timelines, decision logs, and notifications.

Measure time from decision to safe state—not just pipeline completion time.

### 5.5. Feature Flags and Kill Switches

Feature flags shrink blast radius quickly when new features break. Rehearse disabling flags, checking cache/propagation states, and verifying legacy paths. Kill switches require owners, permissions, audits, and re-enable conditions; never create switches nobody owns.

## 6. Rehearsing Backup and Data Recovery

### 6.1. Distinguishing Backups, Snapshots, Replication, and Archives

- **Backup:** data copy supporting point-in-time or chained recovery.
- **Snapshot:** storage/database state at an instant; depending on platform, may be crash-consistent or application-consistent.
- **Replication:** copies changes elsewhere; can also replicate bugs or accidental deletions.
- **Archive:** long-term retention, typically optimized for compliance/retention rather than rapid recovery.

Replication does not replace backups. Snapshots do not prove restorability. Archives may miss RTO due to retrieval times.

### 6.2. Determining the Recovery Point

Select the appropriate backup/snapshot/PITR point and record:

- Timestamp, timezone, and consistency boundary.
- Database/schema versions and encryption key dependencies.
- Transaction log/binlog/WAL ranges to replay.
- Out-of-database state such as objects, queues, or provider references.
- Target RPO and actual measurement method.

When restoring multiple datastores, define a consistent recovery point across them or establish reconciliation to resolve divergence.

### 6.3. Restoring in an Isolated Environment

Restore tests should start in isolated environments with proper access, networks, and credentials. Verify:

1. Backups are readable and decryptable.
2. Restore finishes and databases/services boot.
3. Schemas/versions match the application.
4. Row counts, key ranges, checksums, or aggregates match.
5. Referential integrity and business invariants hold.
6. Applications read/write within test scope.
7. Events/outboxes/queues can resume per plan.

Never connect restored environments to live production providers or send real notifications/charges. Use approved test credentials and endpoints.

### 6.4. Point-in-Time Recovery (PITR)

PITR restores to a moment right before corruption if logs/transaction history remain intact. Rehearsals must specify target timestamps, timezone handling, last included transactions, and handling of post-recovery-point data.

Post-PITR, transactions occurring after the recovery mark may require replay or reconciliation. Never blindly replay all events if external side effects may have occurred already.

### 6.5. Post-Restore Data Validation

Verify across multiple levels:

- **Storage/technical:** databases open; indexes and replication states valid.
- **Structural:** schemas, constraints, foreign keys, and partitions intact.
- **Record-level:** business keys, timestamps, versions, and states.
- **Aggregate:** counts, sums, checksums, and state distributions.
- **Business:** invariants like monetary totals, inventory balances, and payment/order alignment.
- **Downstream:** outboxes, events, search indexes, caches, and provider states reconciled.

Never check total counts alone. Two datasets with identical row counts can hold different records or corrupted states.

### 6.6. Measuring Actual Restore Time and RPO

Record start times, wait steps, restore durations, validation, service opening, and business journey completion. Calculate RPO from the latest verifiable data—not the backup file timestamp. Compare against targets and log gaps.

## 7. Rehearsing Failover

### 7.1. Defining Failure Domains

Failover spans instances, zones, regions, clusters, accounts, or providers. Identify which failure domain is assumed lost and which shared components remain single points of failure: identity, DNS, networking, control planes, secrets, artifact registries, brokers, or providers.

A standby region is not independent if both regions depend on the same failing control plane or credential service.

### 7.2. Active-Passive and Active-Active

| Model | Characteristics | Risks to Test |
|---|---|---|
| Active-passive | One primary site serves; backup waits to absorb load | Promotion, replication lag, warm-up, and capacity |
| Active-active | Multiple sites serve traffic concurrently | Conflicts, consistency, routing, duplicates, and split-brain |
| Pilot light | Minimal platform kept ready, scaled when needed | Provisioning times, quotas, and dependency startup |
| Warm standby | Backup site runs at reduced capacity | Scale-up, cache warm-up, and traffic ramp |

No model is automatically superior. Choose by RTO/RPO, cost, data semantics, and operability.

### 7.3. Fencing and Preventing Split-Brain

Before transferring write authority, guarantee the old primary cannot accept stray writes. Fencing may rely on leases, epochs/terms, quorums, network isolation, or platform controls. Changing DNS or load balancers alone does not stop an old writer from mutating data.

Rehearsals must prove only the legitimate writer can commit. If fencing cannot be confirmed, halt failover or keep the system read-only per policy.

### 7.4. Capacity and Dependencies in the Standby Site

Verify:

- Compute, memory, storage, and network capacity.
- Cloud/provider quotas and autoscaling limits.
- Database replicas, replication lag, and connection limits.
- Secrets, certificates, workload identities, and access policies.
- DNS, routing, load balancers, and health probes.
- Queues/brokers, consumer concurrency, and retention.
- Observability, paging, and incident tooling.
- External provider allowlists, callback URLs, and region restrictions.

The standby site needs enough capacity for committed loads. If only partial service is feasible, define priority ordering and degraded modes.

### 7.5. Controlled Traffic Shifting

Failover must follow rehearsed steps: verify trigger conditions, fence/stop old writers, promote data services, verify dependencies/configs, shift partial traffic, run synthetic/business journeys, then ramp traffic. Monitor errors, latency, saturation, data consistency, and queues.

DNS TTLs and client caches can cause staggered traffic shifts. Measure live traffic at both sites rather than trusting updated DNS configs alone.

## 8. Rehearsing Failback

### 8.1. Why Failback Is a Separate Exercise

Post-failover, the standby site has accepted new writes. The old primary may lag behind, hold stale config, or have been repaired during the incident. Shifting traffic back without proper synchronization and fencing risks losing writes or creating competing data sources.

Plan failback as a controlled migration—not a simple DNS reversal.

### 8.2. Pre-Failback Conditions

- Root cause at the primary site is resolved and stable.
- Primary site passed security, configuration, and capacity checks.
- Current data source of truth is identified.
- New writes on the active site are replicated or have a migration plan.
- Replication direction and lag are measured.
- Fencing/leadership transfer is verified.
- Traffic routing and cache/DNS propagation are accounted for.
- A rollback plan for the failback itself exists.

### 8.3. Sample Failback Procedure

1. Announce the failback window and assign owners/approvers.
2. Verify primary site readiness and stability of the failure domain.
3. Sync data from the active site to the primary site in the approved direction.
4. Wait for replication lag to drop within threshold and check consistency.
5. Prepare fencing/leadership transfer so only one writer is active.
6. Shift partial traffic and run synthetic/business validation.
7. Ramp traffic gradually, watching SLIs/SLOs and data state.
8. Confirm queues, scheduled jobs, and consumers run only in the intended site.
9. Keep the standby site recoverable per policy.
10. Close the change, save evidence, and update runbooks.

### 8.4. Post-Failback Verification

Verify zero lost or duplicated writes, no double-processed queues, no scheduled jobs running concurrently in both sites, accurate webhook/callback targets, and completed user journeys. Do not decommission the standby site or purge recovery states the moment traffic shifts.

## 9. Recovering Queues, Events, and Side Effects

### 9.1. Classifying Message States

Post-restore/failover, categorize messages: unpublished, published-unconsumed, in-flight, committed, retrying, DLQ, or indeterminate outcome. Broker offsets/checkpoints and consumer transaction states may be out of sync.

### 9.2. Idempotency and Duplicate Protection

Replays can re-trigger side effects. Consumers need stable event IDs/idempotency keys and durable processed/inbox state. For external providers, query operation references before retrying if prior outcomes are unknown.

### 9.3. Ordering and Partitioning

Check ordering keys, sequences/versions, and partition ownership. Post-failover, new consumers must not process older events after newer ones in ways that regress business state. When ordering cannot be guaranteed, buffer or reconcile by business key.

### 9.4. Backlog Drain

Track queue depth, oldest message age, publish/consume rates, retries, and DLQs. Raising concurrency recklessly can overload newly recovered databases/providers. Ramp drain rates step-by-step while watching saturation, downstream rate limits, and business completion.

### 9.5. Expired Work and Deadlines

Do not blindly replay every message. Tasks may have passed deadlines or become invalid after business state changed. Define expiry policies, compensation, and manual reviews before redriving.

## 10. End-to-End Business Journey Verification

### 10.1. Choosing Safe Synthetic Transactions

Design dedicated test accounts/tenants and datasets to exercise live paths without impacting real customers. Specify cleanup or test-data tagging. When safe synthetic end-to-end tests are impossible, use controlled business validation and state limitations explicitly.

### 10.2. Checking Completion Conditions

For every journey, verify:

- Triggers are accepted properly.
- Intermediate states are valid.
- Critical side effects occur once or per defined semantics.
- Source and downstream data remain consistent.
- Events/webhooks emit and process.
- Users or consumers receive final outcomes.
- Completion times meet targets.

### 10.3. Business Invariants

Example invariants:

- Total captured payments never exceed authorized order amounts.
- A reservation is never released twice.
- Each order has at most one fulfillment action per version/intent.
- Event sequences never regress business state to older versions.
- Every `UNKNOWN` transaction is classified/reconciled.
- Inventory counts and reservations match business rules.

Invariants must be confirmed by business/data owners. Never use a crude aggregate count in place of relational data checks.

### 10.4. Partial and Degraded Recovery

If only partial features/regions operate, record exact scope, user cohorts, limitations, durations, and exit criteria back to full mode. Never call recovery "full" while backlogs, data mismatches, or critical journeys remain unresolved.

## 11. Observability Throughout Rehearsals

### 11.1. Timelines and Evidence

Record unified timestamps for:

- Exercise start and change/incident declarations.
- Deployment/rollback/restore/failover/failback decisions.
- Start and end of every step.
- Recovery points and replication states.
- Traffic shifts and synthetic journey results.
- SLI/SLO recovery, backlog drain, and reconciliation.
- Stops/resumes, deviations, and final decisions.

Every piece of evidence requires source, timestamp/timezone, scope, collector, and link/reference. Never put secrets or sensitive payloads in exercise logs.

### 11.2. Minimum Dashboards

Dashboards should display:

- Deployment versions/cohorts and rollout progress.
- Availability, error rates, latency, and saturation.
- Database health, replication lag, recovery points, and locks.
- Queue depth, oldest age, consumer lag, retries, and DLQs.
- Traffic per region/site and routing state.
- Dependency/provider latency, quotas, and error rates.
- Business journey completion, pending age, and mismatches.
- Elapsed/actual RTO/RPO versus targets.
- Backup/restore job statuses and validation results.

### 11.3. Alerting and Escalation

Verify alerts reach the right primary/secondary responders with accurate severities and working runbook links. Rehearsals must prove responders acknowledge, assign an IC, and page right owners. If alerts fail to arrive or dashboards go stale, log a finding—do not overlook it just because the drill finished manually.

### 11.4. Measuring Actual Durations

Measure step-by-step instead of total time alone: detection, decision, approval, execution, validation, traffic restore, journey recovery, and backlog/data completion. This pinpoints real process bottlenecks.

## 12. Comprehensive Rehearsal Scenarios

### 12.1. Scenario A – Deployment Causing Regression and Rollback

**Setup:** a new release raises errors on a specific route or limited cohort.

**Exercise:** deploy canary, watch SLIs, detect threshold breach, assign IC/Technical Lead, halt rollout, decide rollback or toggle feature flag, execute, and verify business journeys.

**Evidence:** versions/cohorts, alerts, decision logs, rollback duration, pre/post SLIs, data/queue states, and communications.

### 12.2. Scenario B – Database Corruption or Accidental Deletion

**Setup:** a representative dataset is corrupted or lost in an isolated environment.

**Exercise:** determine recovery point, restore backup/PITR, check schemas, keys, and invariants, replay valid transactions/events, and reconcile downstream.

**Evidence:** backup references, restore duration, recovery timestamp, actual RPO, mismatch reports, and business validation.

### 12.3. Scenario C – Region Outage and Failover

**Setup:** simulate loss of primary region or essential failure domain.

**Exercise:** confirm incident, fence old writers, promote replicas, check identities/secrets/networking, shift traffic in phases, run synthetic journeys, and process backlogs.

**Evidence:** failover timeline, replication lag, fencing proof, traffic split, RTO, journey SLIs, and data consistency.

### 12.4. Scenario D – Failback After Primary Site Recovers

**Setup:** primary site returns, while newest data lives in the standby site.

**Exercise:** sync data, verify replication, prepare fencing/leadership transfer, shift canary traffic, verify event/cron ownership, and complete failback.

**Evidence:** replication direction/lag, writer identity, traffic timeline, loss/duplicate checks, and post-failback SLIs.

### 12.5. Scenario E – Dependency Recovers with Remaining Backlog

**Setup:** provider or broker is healthy again, while queue backlogs and unknown transactions remain.

**Exercise:** classify messages, check idempotency/ordering/deadlines, execute bounded replay, reconcile side effects, and verify journey completion.

**Evidence:** queue age, retries/DLQs, replay rate, mismatches, completion rate, and drain time.

### 12.6. Combining Scenarios

Once baseline paths are proven, organizations may combine deployment regressions with regional degradation or post-migration restores. Combine only when guardrails and participants are ready; avoid making exercises so complex that failure causes become untraceable.

## 13. Rehearsal Facilitation Workflow

### Before the Rehearsal

1. Define objectives, scope, scenario, and success criteria.
2. Assess risks, blast radius, data sensitivity, and approvals.
3. Assign Exercise Lead, owners, executors, observers, and abort authority.
4. Verify runbooks, access, artifacts, backups, monitoring, and communications.
5. Capture baseline SLIs/SLOs, data states, queues, and capacity.
6. Notify stakeholders and set schedules/rollback windows.

### During the Rehearsal

1. Open exercise/incident record and log start time.
2. Confirm preconditions and go/no-go.
3. Execute steps per runbooks and checkpoints.
4. Record evidence, decisions, deviations, and timings.
5. Watch guardrails; abort if stop conditions trigger.
6. Run business validation and data reconciliation.
7. Confirm full/degraded/partial recovery status.

### After the Rehearsal

1. Restore the exercise environment and revoke temporary permissions.
2. Confirm no test traffic, jobs, or credentials linger.
3. Compile RTO/RPO and milestone timings.
4. Compare outcomes against objectives, evidence, and gaps.
5. Hold a blameless debrief.
6. Create action items with owners, priorities, due dates, and acceptance criteria.
7. Update runbooks, dashboards, alerts, and ORR evidence.
8. Re-rehearse critical parts after remediation.

## 14. Runbook and Rehearsal Plan Templates

### 14.1. Exercise Plan Template

```yaml
recovery_exercise:
  id: <exercise-id>
  service: <service-name>
  scenario: <deployment-rollback-data-restore-failover-failback>
  environment: <isolated-staging-or-approved-production-scope>
  exercise_lead: <person-or-role>
  service_owner: <owner>
  technical_lead: <owner>
  data_owner: <owner>
  observer: <person-or-role>
  objectives:
    - <measurable-objective>
  scope:
    components: <component-list>
    regions: <region-list>
    journeys: <critical-journey-list>
    exclusions: <explicitly-excluded-scope>
  targets:
    rto: <duration>
    rpo: <duration>
    journey_completion: <target>
  preconditions:
    - <backup-access-monitoring-approval>
  guardrails:
    stop_conditions:
      - <measurable-condition>
  steps:
    - id: S1
      action: <action>
      owner: <person-or-role>
      expected_result: <result>
      evidence: <evidence-reference>
  recovery_validation:
    data_integrity: <validation-reference>
    business_journey: <synthetic-or-business-check>
  communications: <channel-and-cadence>
  findings: <action-tracker-reference>
```

### 14.2. Rehearsal Result Template

| Field | What to Record |
|---|---|
| Exercise ID | Drill identifier and scenario |
| Scope | Service, environment, region, data, and journeys |
| Actual timeline | Step-by-step and decision timestamps |
| RTO target/actual | Start mark, completion condition, and measured duration |
| RPO target/actual | Recovery point and measured data gap |
| Deployment/rollback | Versions, artifacts, triggers, and outcomes |
| Failover/failback | Traffic, writers/fencing, replication, and stability |
| Data validation | Counts, keys, checksums, invariants, reconciliation |
| Business validation | Journey completion, latencies, and user states |
| Deviations | Differences from runbooks and causes |
| Findings | Severities, owners, deadlines, and acceptance criteria |
| Decision | Pass, conditional pass, or fail per defined criteria |

## 15. Evidence for Operational Readiness Review

| Item | Evidence to Prepare | Verification Method |
|---|---|---|
| Deployment | Release artifacts, versions, canary policies, go/no-go, and validation | Rehearse deploy and halt rollout on threshold breach |
| Rollback | Triggers, prior artifacts, compatibility, timings, and post-checks | Execute rollback/roll-forward in representative environment |
| Backup/restore | Backup inventory, retention, encryption, restore logs, and recovery points | Actual restore and data integrity checks |
| RTO/RPO | Targets, measurement methods, and actuals from exercises | Compare timestamps/recovery points against targets |
| Failover | Failure domains, fencing, replication, traffic shifts, and capacity | Failover drill with business journey validation |
| Failback | Data sync, writer transfer, traffic ramp, and fallback | Return-to-primary drill checking loss/duplicates |
| Data integrity | Sources of truth, invariants, reconciliation, and unknown outcomes | Reconcile business keys, aggregates, and downstream states |
| Queue recovery | Offsets/checkpoints, idempotency, ordering, DLQs, and replays | Bounded replay and side-effect verification |
| Observability | Dashboards, alerts, logs, traces, audits, and paging | Verify alert routes and complete evidence |
| Roles/runbooks | Owners, ICs, executors, verifiers, escalations, and runbooks | Have a different on-call execute or tabletop |
| Communications | Internal/customer updates, cadence, and approvers | Simulate outage and status updates |
| Exercise governance | Plans, approvals, observer notes, results, and action trackers | Review outcomes with service/platform/business owners |

### 15.1. Readiness Criteria

Deployment and recovery capabilities are considered ready when:

- Deployment plans, go/no-go, canaries, and stop criteria are clear.
- Prior and target artifacts/versions are identifiable; compatibility and points of no return are understood.
- Rollback or roll-forward has been rehearsed with an owner and validation.
- Backups/PITR can restore; actual RPO is measured and data integrity verified.
- Failover has fencing, replication, capacity, routing, and business validation.
- Failback has data sync, writer transfer, and zero-loss/zero-duplicate checks.
- Queue/event replays enforce idempotency, ordering, deadlines, and reconciliation.
- RTO/RPO and journey completion meet targets or gaps are formally accepted.
- Dashboards/alerts/paging work during drills and evidence is preserved.
- Runbooks are executable by alternate on-call responders; roles/approvals/escalations are clear.
- Findings have owners, deadlines, priorities, and acceptance criteria.
- Temporary actions, credentials, test traffic, and test data are cleaned/revoked post-drill.

If backups have never been restored, failover never checked fencing, or rollbacks never verified compatibility, never conclude recovery readiness from design docs alone.

## 16. Pre-Production Checklist

### Planning and Safety

- [ ] Measurable objectives, scope, and explicit exclusions exist.
- [ ] Exercise Lead, owners, approvers, executors, verifiers, and abort authority are assigned.
- [ ] Approvals/change records, communications, and escalations are ready.
- [ ] Preconditions, baselines, monitoring, and recovery environments are ready.
- [ ] Quantitative stop conditions and abort authorities are defined.

### Deployment and Rollback

- [ ] Artifacts/versions/configs are accurate with provenance.
- [ ] Rolling/blue-green/canary strategy matches architecture.
- [ ] Mixed-version/schema/event compatibility is checked.
- [ ] Rollback triggers, points of no return, and roll-forward plans are clear.
- [ ] Rollbacks/feature flags are rehearsed with business validation.

### Data Recovery

- [ ] Backups/PITR are checked for access, encryption, retention, and restoration.
- [ ] Actual recovery points and RPOs are measured.
- [ ] Schemas, keys, aggregates, and business invariants are verified.
- [ ] Event/queue/provider side effects have replay/reconciliation policies.
- [ ] Unknown outcomes, duplicates, and partial restores are handled.

### Failover/Failback

- [ ] Failure domains and shared dependencies are identified.
- [ ] Fencing against old writers and split-brain is tested.
- [ ] Backup regions/sites have capacity, secrets, identity, networking, and observability.
- [ ] Traffic shifts include canaries/ramps and stop conditions.
- [ ] Failback includes data sync, writer transfer, and post-checks.

### Verification and Exercise Closure

- [ ] Critical business journeys finish within criteria.
- [ ] SLIs/SLOs, RTO/RPO, backlogs, and reconciliation are verified.
- [ ] Timelines, decision logs, and evidence cite sources/timestamps.
- [ ] Temporary permissions, test traffic, jobs, and test data are cleaned post-drill.
- [ ] Findings have owners/deadlines and clear readiness decisions.

## 17. Common Pitfalls

**Checking only green deploy pipelines.** Successful pipelines do not prove business journeys, data, or downstreams work. Check SLIs and representative journeys.

**Assuming rollback is always possible.** Schemas/data/side effects may have crossed points of no return. Rehearse compatibility and roll-forward.

**Treating successful backup jobs as restore readiness.** Backups may be corrupt, lack keys, or miss RTO. Run periodic restores and validation.

**Measuring RPO by backup timestamps.** RPO is the verifiable data recovery point, potentially requiring transaction logs and reconciliation. Measure the actual data point.

**Failover via DNS flips alone.** Old writers may keep mutating data and DNS caches may hold stale traffic. Test fencing, routing, and live traffic.

**Skipping failback rehearsals.** Returning to the primary site does not mean new data synced cleanly. Test replication direction, writer transfers, and loss/duplicates.

**Opening consumers immediately post-restore.** Old messages can trigger duplicate or out-of-order side effects. Verify idempotency, ordering, deadlines, and replay rates.

**Checking only component health.** Healthy pods/databases/brokers do not guarantee completed business journeys. Run synthetic/business validation.

**Lacking stop conditions.** Exercises can cause out-of-scope impact. Quantify guardrails and grant abort authority to designated individuals.

**Omitting timings and evidence.** Makes comparing RTO/RPO or proving improvements impossible. Record timelines and data sources throughout.

**Ending drills without revoking permissions/test artifacts.** Temporary access, traffic routes, or test data may linger. Include cleanup steps and a verifier.

## 18. Sustaining Comprehensive Validation Capability

Deployment and recovery capabilities shift as architectures, data, schemas, cloud platforms, providers, regions, or SLOs evolve. Every major change demands re-evaluating deployment strategies, rollback compatibility, backup/restore, failover/failback, and business validation. Never rely indefinitely on old drill outcomes once failure domains or dependencies change.

Schedule drills by criticality and risk. Critical journeys require more frequent validation; rehearse after major changes, severe incidents, or detected backup/replication/alerting gaps. Rotate executors to ensure runbooks work beyond their original authors.

Track trends in actual RTO/RPO, rollback durations, failover times, journey recovery times, backlog drain times, data mismatches, and action item closure. Use results to tune capacity, automation, permissions, runbooks, and system design. If targets fall short, decide explicitly whether to narrow scope, add controls, or accept risk with proper authority before production.

Service owners own end-to-end readiness; release owners manage deployments; data owners own recovery points and integrity; platform/network owners manage failover/failback; operations/on-call teams execute runbooks; security/IAM owners govern permissions and audits; business owners confirm completion conditions and degraded modes; Exercise Leads compile evidence and action items. Service records must name owners, backups, rehearsal schedules, and evidence storage locations.

A service holds credible recovery evidence only when teams execute deployment, rollback, data recovery, and failover paths within controlled bounds, measure actual timings, verify data and business journeys, and remediate uncovered gaps. End-to-end rehearsals turn recovery plans into verifiable operational capability and ground safe production handoff decisions.
