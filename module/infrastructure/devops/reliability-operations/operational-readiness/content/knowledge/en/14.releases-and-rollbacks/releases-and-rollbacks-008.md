# Rehearsing Rollback Before It Is Needed in an Incident

A release may start failing only after receiving production traffic: latency climbs, transaction failure rates spike, workers fail to process messages, or a configuration change breaks dependency connectivity. When that happens, operations must return the service to a safe state quickly. If rollback exists merely as a one-liner in a deployment plan without ever having been executed, responders may discover too late that the old artifact is gone, migrations are incompatible, permissions are missing, or traffic cannot shift back.

Within the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, operational readiness assessment covers ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response. Rehearsing rollback before an incident occurs proves the team can recognize rollback triggers, make decisions under proper authority, restore the appropriate version and configuration, verify functionality, and protect data generated during the release window.

This lesson guides how to distinguish application rollback from data recovery, prepare compatibility conditions, design rehearsal scenarios, execute step by step, verify results, measure recovery times, and retain evidence for Operational Readiness Review (ORR). The goal is to make rollback repeatable, accountable, and bounded by clear safety limits.

## 1. Why Rehearse Rollback?

Rollback is an impact-mitigation option when a new version, configuration, or infrastructure change causes failures. The procedure must function under time pressure while users are impacted and teams may lack access to certain systems.

Rehearsing ahead of time uncovers:

- Previous version artifacts are no longer in the registry or cannot be redeployed.
- Old manifests, IaC, configurations, or secret references have been altered.
- The new database schema is incompatible with the old application.
- Traffic routing or load balancers cannot revert to the old pool.
- On-call responders lack permissions to execute rollback or lack approval authority.
- Migrations deleted or transformed data, preventing a clean return to prior state.
- Queues hold messages in a new schema unreadable by old consumers.
- Feature flags were enabled and created irreversible side effects.
- Runbooks lack verification steps, causing teams to think rollback succeeded while errors persist.

Rehearsals also align terminology and responsibilities across service owners, release owners, platform, data, security, and on-call. When an incident strikes, everyone knows who has authority to halt the rollout, who decides on rollback, who executes it, and who confirms recovery.

## 2. Distinguishing Rollback, Roll-Forward, and Restore

These actions may appear together during an incident, yet they are not interchangeable.

| Action | Objective | Example |
|---|---|---|
| Rollback release | Return application or config to a known-stable version | Redeploy image from the previous release |
| Roll-forward | Fix fault with a newer version when reverting to old is unsafe or incompatible | Release a patch compatible with the current schema |
| Restore data | Recover data from backup or point-in-time recovery | Restore database to a timestamp prior to corruption |
| Traffic failback | Shift traffic back to a prior region, cluster, or pool | Switch load balancer back to blue environment |
| Compensation | Execute compensating business actions for committed side effects | Refund a charged payment when an order cannot complete |

Application rollback does not automatically restore data. Redeploying an old image does not revert records written by the new version, undo third-party transactions, or restore dropped database columns.

A release plan must explicitly state rollback scope: binary/image, configuration, feature flags, routing, schema, data, queues, and dependencies. For each item, determine whether rollback is viable or requires forward-fix/restore.

## 3. Defining Rollback Triggers and Decision Authority

Rollback must be triggered by observable criteria, not merely a hunch that a release "looks off."

### Technical and Business Triggers

Signals that can trigger rollback evaluation:

- Error rate exceeds approved thresholds or spikes sharply above baseline.
- p95/p99 latency breaches SLO for a defined duration.
- Availability SLI or transaction success rate degrades.
- Error budget burn rate spikes abnormally.
- Crash loops, startup failures, or readiness failures across multiple instances.
- Queue lag, retries, or dead-letter counts exceed limits.
- Database locks, connection pool saturation, or query latency climb post-release.
- Data discrepancies, duplicate transactions, or mapping errors with business impact.
- Security alerts, unexpected access permissions, or leaked secrets.
- Critical dependency unreachable due to new changes.

Exact thresholds must match the service's SLIs/SLOs and criticality. A severe security flaw or corrupted data can demand halting the release even while availability dashboards remain green.

### Authority and Roles

Define upfront:

- Who has authority to declare a release needs rollback.
- Who has authority to stop rollout or close traffic.
- Who executes redeployment or routing switches.
- Who owns schema and data integrity.
- Who approves restore or compensation actions.
- Who communicates incident status and updates stakeholders.
- Who confirms rollback completion criteria.

In severe incidents, runbooks may empower the incident commander or on-call lead to halt the rollout immediately to bound blast radius, then complete formal approvals per process. Explicitly document this authority rather than leaving responders to guess.

### Distinguishing Stop, Rollback, and Forward-Fix

- **Stop rollout:** cease pushing the new version to additional instances or traffic.
- **Rollback:** revert to a known-stable version when application, config, and data are compatible.
- **Forward-fix:** fix forward from current state when rollback could cause errors or data loss.
- **Restore:** recover data when corruption/loss occurs and an appropriate recovery point exists.

Not every incident warrants rollback. If the fault lies in an external dependency and the new version is not the cause, rollback can complicate recovery. Reconcile timelines, telemetry, and recent changes before choosing an action.

## 4. Preparing Rollback Conditions Before Release

Rollback starts at release design. If artifacts, configs, schemas, or data are incompatible, last-minute rehearsals will merely expose an unexecutable plan.

### Artifacts and Release Metadata

Each release requires:

- Immutable artifact/image with clear version or digest.
- Release manifest identifying the exact deployed version.
- Corresponding configuration and feature flags.
- Dependency and runtime versions.
- Schema version and migration references.
- SBOM, signatures, or artifact check evidence per security workflows.
- Redeployment instructions and backup artifact sources.

Never rely on overwritable tags like `latest` to identify rollback versions. Use verified immutable digests or versions.

### Configuration and Feature Flags

Record pre- and post-release configuration, including:

- Endpoints and routing.
- Timeouts, retries, pool sizes, and concurrency.
- Feature flags, rollout percentages, and audiences.
- Secret references/versions and certificate references.
- Network policies, permissions, and service identities.
- Autoscaling policies and resource limits.

If new configurations cause side effects or alter data, toggling off a feature flag does not automatically undo what happened. Document which flags merely control execution paths and which alter data writes or external integrations.

### Database and Schema Compatibility

An expand-and-contract strategy preserves concurrent operation between old and new versions:

1. Expand: add new schema elements while keeping the old version compatible.
2. Deploy: deploy a version supporting the new schema.
3. Backfill: transform data and verify.
4. Switch: move reads/writes to the new structure.
5. Observe: monitor correctness and performance.
6. Contract: delete old structures only after no consumers depend on them and the rollback window ends.

Destructive migrations or column drops before the rollback window closes render reverting to the old version unviable. Separate contraction from the main release or prepare an approved forward-fix/restore with accepted risk.

### Queue and Event Contracts

If the new version emits messages under a new schema, old consumers must be able to read them or messages must be versioned. Document:

- Schema versions and compatibility policies.
- Which releases producers and consumers currently run.
- Whether unprocessed messages can be read by old consumers.
- Whether publishing can pause or queues can drain.
- Whether replays can induce duplicate side effects and how idempotency is protected.

Never revert consumers to an older version while queues hold messages the old version cannot parse, unless a verified transformation or message isolation step exists.

## 5. Planning a Rollback Rehearsal

Rehearsals need clear objectives, scope, and success criteria. Teams can begin with tabletop walkthroughs, then execute real tests in staging or a controlled production scope.

### Defining Objectives

Examples:

- Measure time from rollback decision to traffic recovery.
- Verify the prior artifact can be fetched and deployed.
- Prove old config and secret references remain usable.
- Verify routing reverts to the stable pool.
- Confirm the new schema remains compatible with the old app.
- Verify workers and queues continue processing accurately.
- Evaluate responder access permissions and coordination.
- Verify SLIs/SLOs recover post-rollback.

### Choosing a Rehearsal Type

| Type | Execution | Value |
|---|---|---|
| Tabletop | Walk through runbooks and decisions using hypothetical scenarios | Exposes missing roles, permissions, info, and steps |
| Component rehearsal | Test rolling back a single service or worker in a test environment | Checks artifacts, configs, health checks, and local data |
| Staging end-to-end | Execute release, generate test traffic, trigger rollback condition, and roll back | Validates the full path in a production-like environment |
| Canary rollback | Stop or shift back a small slice of approved traffic | Checks routing behavior and observability under real conditions |
| Production exercise | Controlled exercise in production under an approved change | Verifies real procedures under strict blast radius and monitoring |

There is no need to start with a production exercise. Choose a rehearsal level suited to risk, maturity, and isolation capability. Any production test requires approved scope, approver, stop conditions, and confirmed recovery paths.

### Defining Scope and Safety Conditions

Prior to rehearsal, document:

- Affected service, region, cluster, tenant, and traffic share.
- Current release and target rollback release.
- Data and dependencies potentially impacted.
- Participants, commander, and observers.
- Exercise window and communication channels.
- SLIs/SLOs and test abort thresholds.
- Backup/restore points and recovery plans.
- Actions strictly prohibited during the exercise.

Do not use real data or call external providers in ways that create real transactions without approval. Use sandboxes, synthetic data, test tenants, or sanitized traffic replay.

## 6. Rehearsal Scenarios and Success Criteria

A strong scenario specifies initial signals, decision criteria, actions, expected outcomes, and evidence to collect.

### Sample Scenario

| Element | Details |
|---|---|
| Scenario | New release raises order creation failure rate above threshold |
| Detection | Error rate alert and synthetic order check |
| Decision | Incident commander halts rollout and approves rollback |
| Action | Shift traffic to prior release while keeping schema compatible |
| Verification | Place test order, read status, check queue and database |
| Monitoring | Error rate, p95 latency, queue lag, and business success |
| Completion criteria | SLIs/SLOs return to thresholds; zero corrupted data or lost messages |
| Evidence | Timeline, deployment events, dashboards, logs, and sign-off |

### Acceptance Criteria

- The team detects triggers and halts rollout within target time.
- Authorized personnel make decisions following the process.
- Old artifact/config is identified and deployed accurately.
- Traffic shifts back to the stable version.
- Database and message contracts remain compatible.
- Critical end-to-end functionality works after rollback.
- Zero duplicate side effects, lost data, or misprocessed queue messages occur.
- SLIs/SLOs recover within target bounds.
- Runbooks and evidence are updated from actual results.

If a step succeeds only because someone knew an undocumented command, log it as a gap to fix. The objective is that any qualified on-call responder can execute the procedure from handed-over documentation.

## 7. Reference Rollback Procedure

Exact ordering depends on platform and architecture. A general procedure may include:

1. Confirm incident, impact scope, and implicated release.
2. Halt rollout or block new traffic from reaching the faulty version.
3. Record state, timeline, metrics, and evidence before making changes.
4. Confirm target release, artifact digest, and configuration to restore.
5. Verify schema, event, and data compatibility.
6. Execute application/config or traffic rollback per runbook.
7. Wait for startup and readiness checks to pass; never route traffic to instances merely because processes started.
8. Run smoke tests and synthetic tests on critical functions.
9. Verify workers, queues, schedulers, and dependencies.
10. Monitor SLIs/SLOs, error rates, latency, saturation, and business invariants.
11. Decide to reopen traffic in waves or hold degraded mode.
12. Record timings, results, exceptions, and verifiers.

~~~mermaid
flowchart TD
    A[Alert or release fault detected] --> B[Assess impact and trigger]
    B --> C{Rollback needed?}
    C -- No --> D[Continue investigating or forward-fix]
    C -- Yes --> E[Halt rollout and preserve evidence]
    E --> F[Verify artifact, config, and data compatibility]
    F --> G{Rollback safe?}
    G -- No --> H[Select forward-fix or recovery plan]
    G -- Yes --> I[Deploy stable release]
    I --> J[Readiness and smoke tests]
    J --> K{Functions and SLIs/SLOs met?}
    K -- No --> H
    K -- Yes --> L[Reopen traffic under control]
    L --> M[Monitor and sign off]
~~~

### Preserving Evidence Before Changing State

During an incident, do not delay urgent mitigation just to over-collect data. Still, capture at minimum:

- Release ID, image digest, and deployment timeline.
- Metrics/alerts at time of detection.
- Relevant logs, traces, and correlation IDs.
- Schema version, migration state, and queue checkpoints.
- Feature flag/configuration state.
- Decision, approver, and timestamp.

This information supports root-cause investigation and confirms rollback addressed the actual fault.

## 8. Handling Database Migrations and Post-Release Data

This is typically what makes rollback hardest. An application can revert to an old image within minutes, yet data written under a new structure may be incompatible.

### When Application Rollback Is Viable

Rollback is generally more feasible when:

- Migrations only added new columns or tables that the old version can ignore.
- New defaults and constraints do not alter legacy write behavior.
- The old version can still read records created by the new version.
- Event/message schemas remain backward-compatible.
- No data was deleted or irreversibly transformed.

### When Direct Rollback Should Be Avoided

- Old columns were dropped or repurposed.
- New data exists exclusively in new structures.
- The old version overwrites or drops critical new fields.
- New messages are incompatible with old consumers.
- Migrations caused external side effects or altered ledgers.
- Restoring the database to an earlier point would wipe valid post-release transactions.

In these cases, consider a forward-fix, a controlled reverse migration, temporary dual-read/dual-write, or PITR/restore after assessing potential data loss. Never run down migrations merely because a tool has a rollback command; down migrations may fail to safely reverse data.

### Distinguishing Schema Rollback and Data Rollback

Schema rollback alters database structure. Data rollback may require transforming values or restoring from backup. Both carry different risks and execution durations.

Prior to rehearsal, specify:

- Which migrations are reversible and under what conditions.
- Which migrations allow forward-fix only.
- How new data created post-cutover is handled.
- Reconciliation steps prior to switching writers.
- RPO, backup point, and restore duration.
- Who holds authority to approve restores or intentional data loss.

## 9. Queues, Events, and External Side Effects

Release rollback can revert producers or consumers while queues still hold messages generated by the new version.

Verify:

- Are old/new producers schema-compatible with current consumers?
- Can unprocessed messages drain prior to rollback?
- Should queues be held, consumers paused, or compatible consumers routed?
- Can event replay create duplicate side effects?
- Do inbox/deduplication and idempotency keys remain valid after rollback?
- Do published outbox events require reconciliation?

For payments, emails, webhooks, or external systems, application rollback cannot recall executed side effects. Use operation IDs, provider references, and reconciliation to determine state; compensation requires approval and dedicated idempotency.

Never purge queues or reset offsets as a default rollback step. Doing so can lose work or replay side effects. Any checkpoint changes require explicit scope and evidence.

## 10. Post-Rollback Verification

Rollback is considered successful only when the service functions accurately at user and business levels. A healthy deployment status is insufficient if the application reads corrupted data or workers fail to process tasks.

### Technical Checks

- Deployment runs the expected release ID and image digest.
- Replica count is adequate and readiness passes.
- Config, secret references, certificates, and feature flags are in the right state.
- Database connections, schema, and migration state are compatible.
- Networks, proxies, and dependencies function properly.
- Queue consumers, schedulers, and workers have recovered.
- No crash loops, retry storms, or abnormal dead-letter growth occur.

### Business Checks

- Execute approved synthetic transactions or test journeys.
- Verify data is created/updated accurately.
- Inspect order, payment, and ledger states.
- Verify events are emitted and processed by consumers.
- Reconcile data across the release window.
- Confirm zero duplicate transactions or unintended side effects.

### SLI/SLO Checks

Monitor at least:

- Availability and request success rate.
- p95/p99 latency.
- Error rates by endpoint and transaction type.
- Throughput and saturation.
- Queue lag, retries, and dead-letter counts.
- Database locks, query latency, and connection pools.
- Error budget burn rate.

Compare against pre-release baselines and SLO targets. Maintain a sufficiently long stability window before declaring recovery based on a few successful requests.

## 11. Measuring Rollback Time and Recovery Completeness

Rehearsals should produce metrics evaluating recovery target compliance rather than simply marking "run succeeded."

### Time Milestones

- Detection time: from fault onset to detection.
- Decision time: from detection to stop/rollback decision.
- Execution time: from rollback start to completed deployment or traffic shift.
- Readiness time: from new artifact startup until ready for traffic.
- Validation time: duration of smoke tests, synthetic tests, and business checks.
- Recovery time: from incident start (or defined convention) until service recovery criteria are met.

Define start and end timestamps before measuring. Do not compare two drills if one measured until deployment healthy while the other measured until business functionality recovered.

### Evaluation Metrics

- Rollback success rate.
- p50/p95 rollback duration across multiple rehearsals.
- Percentage of steps executed manually outside the runbook.
- Percentage of instances/traffic shifted successfully.
- SLI/SLO degradation during rollback.
- Count of data errors or side effects incurred.
- Time required to detect and reconcile data post-rollback.
- Completeness of evidence and sign-off.

Compare recovery duration against the approved RTO. If rollback duration exceeds RTO, adjust release strategy, warm capacity, automation, access permissions, or forward-fix plans.

## 12. Deployment Strategies and Rollback Behavior

### Rolling Deployment

Replaces instance batches with the new version. When faults appear, redeploy the old version in batches while safeguarding serving capacity. Check schema and message compatibility throughout the entire cycle.

### Blue-Green Deployment

Maintains two environments/pools, deploys the new version to the idle pool, then shifts routing. Rollback can shift traffic back to the old pool if it remains running, data is compatible, and no irreversible changes occurred. Do not tear down the old pool too soon.

### Canary Release

Sends only a small percentage of traffic to the new version. Monitor metrics and business outcomes before ramping up. If triggers fire, stop ramping and route canary traffic back to the stable version. Check session affinity, caches, and shared data between both versions.

### Feature Flags

Can disable a feature without redeploying the entire application. However, flags only control behavior; they do not automatically revert generated data or side effects. Test enablement paths, disablement paths, and default states when the flag service is unavailable.

### Comparison

| Strategy | Rollback Method | Critical Conditions |
|---|---|---|
| Rolling | Redeploy old version in batches | Sufficient capacity during replacement; compatible schema |
| Blue-green | Shift routing back to old pool | Old pool remains alive and shared data is compatible |
| Canary | Shift traffic percentage off canary | Fast metrics, accurate routing, and no irreversible side effects |
| Feature flag | Disable new behavior | Fast flag propagation and side effects handled separately |

## 13. Runbooks and Responder Preparation

Runbooks must be clear enough for on-call responders to execute under pressure without guessing commands, permissions, or ordering.

### Runbook Contents

- Activation conditions and rollback thresholds.
- Target release ID/version and artifact digest.
- Verified redeployment commands or workflows.
- Config, secret references, and feature flags to restore.
- Schema, migration, and queue compatibility checks.
- Steps to stop rollout, shift traffic, and drain requests.
- Smoke tests, synthetic tests, and business validations.
- Dashboards, alerts, and recovery confirmation thresholds.
- Actions when rollback fails or is unsafe.
- Escalation paths, owners, and approval authority.
- How to store evidence and close incidents/changes.

### Permissions and Tools

Confirm on-call responders can access:

- Deployment platform and artifact registry.
- Source of truth for configuration and release manifests.
- Secret manager and certificate authority with needed permissions.
- Cloud/network/load balancer control planes.
- Database migration status and backup catalogs.
- Dashboards, logs, traces, and incident communication channels.

If rollback depends on a break-glass account, rehearse obtaining access, MFA, approvals, and auditing. Never write passwords or tokens into runbooks.

### Operational Safeguards

For actions risking data loss or shifting production traffic:

- Identify executor and verifier.
- Use change/incident records to log decisions.
- Clearly display target environment, cluster, and release before execution.
- Include confirmation steps before destructive actions.
- Log execution output and timestamps.
- Define abort conditions if actual state differs from assumptions.

## 14. Example: Rehearsing Order API Rollback

Suppose a new Order API release modifies inventory checking logic. After the canary reaches 10% traffic, synthetic tests and dashboards show order creation failures exceeding thresholds. The database migration only added a new column without dropping old columns; the previous version can still run against the current schema.

The team executes:

1. On-call confirms alerts and saves release ID, dashboards, and sample traces.
2. Release owner halts rollout at 10% and incident commander decides to roll back.
3. Inspect previous release's image digest, config, and feature flags.
4. Shift canary traffic back to the stable pool or redeploy the prior version.
5. Wait for readiness, run synthetic orders, and check database writes.
6. Verify workers, queues, payment operations, and inventory reservations.
7. Reconcile orders created during the canary window; check idempotency and inventory state.
8. Monitor error rate, p95 latency, queue lag, and order creation success across a stability window.
9. Record time from decision to recovery, manual steps, and discovered issues.
10. Update runbooks, open a defect for the inventory logic, and require review before the next release.

During the rehearsal, the team also exercises a secondary scenario: if the migration had dropped old columns, the previous version might fail to run. In that case, the workflow must halt automated rollback and switch to an evaluated forward-fix or restore plan instead of deploying an incompatible binary.

## 15. Evidence Required in Operational Readiness Review

ORR must inspect evidence proving rollback has been prepared and rehearsed under representative conditions.

| Evidence | What to Confirm |
|---|---|
| Rollback policy | Triggers, authority, scope, and rollback/forward-fix criteria |
| Release inventory | Artifact digest, manifest, config, and prior version |
| Compatibility assessment | Schema, data, event, queue, and dependency compatibility |
| Rehearsal plan | Objectives, scope, participants, stop conditions, and environment |
| Rehearsal report | Timeline, executed steps, results, and deviations |
| Validation evidence | Smoke tests, synthetic tests, business checks, and SLIs/SLOs |
| Data safety evidence | Migration state, backup points, idempotency, and reconciliation |
| Runbook | Commands/workflows, permissions, escalation, and failure actions |
| Monitoring | Alerts, dashboards, and recovery confirmation criteria |
| Ownership/sign-off | Approver, executor, and verifier |

### ORR Questions

- Can the prior stable release and its artifact be accurately identified?
- Are rollback triggers tied to SLIs/SLOs and business risk?
- Who holds authority to stop rollout, roll back, and choose forward-fix?
- Are schemas/data/events compatible with the prior version?
- Are destructive migrations deferred until after the rollback window?
- Do queues and external side effects have reconciliation plans?
- Has rollback been rehearsed and timed?
- Do smoke tests and business validations prove functional recovery?
- Can on-call responders execute the runbook using existing permissions?
- Do rehearsal gaps have owners and deadlines?

If rollback exists only on paper or data compatibility remains untested, ORR must record the gap and define mitigations prior to approving release readiness.

## 16. Pre-Handover Checklist

Before confirming rollback readiness:

- [ ] Explicit rollback triggers and thresholds exist.
- [ ] Decision, execution, and verification authorities are assigned.
- [ ] Prior artifacts and release manifests remain accessible with immutable identifiers.
- [ ] Configurations, feature flags, secret references, and routing can be restored.
- [ ] Schemas, migrations, data, and event contracts have been assessed for compatibility.
- [ ] Separate forward-fix/restore plans exist when rollback is unsafe.
- [ ] Queues, workers, idempotency, and external side effects are accounted for.
- [ ] Rehearsals covered stopping rollout, rollback, readiness, and business validation.
- [ ] Rehearsals defined abort conditions, blast radius, and recovery options.
- [ ] SLIs/SLOs, error rates, latency, and business outcomes are monitored post-rollback.
- [ ] Rollback duration is measured and compared against RTO.
- [ ] Runbooks, access permissions, dashboards, and escalations have been tested.
- [ ] Rehearsal evidence, gaps, owners, and deadlines are recorded.
- [ ] Contract/destructive actions occur only after the rollback window closes.

## Conclusion

Rollback is reliable only when the team has prepared artifacts, configurations, permissions, data compatibility, and outcome verification. Rehearsals must cover the entire path from trigger detection, halting rollout, choosing actions, shifting traffic or redeploying, through functional and SLI/SLO checks.

When rehearsals uncover irreversible migrations, incompatible queues, or unreconciled external side effects, teams can design forward-fixes and recovery paths before incidents occur. Recording timings, evidence, gaps, and accountable owners allows Operational Readiness Reviews to evaluate recovery capability based on reality rather than assumptions.
