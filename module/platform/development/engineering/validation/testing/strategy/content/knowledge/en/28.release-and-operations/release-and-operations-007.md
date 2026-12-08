# Defining Planned Stop, Rollback, or Recovery Signals

Within the **VALIDATION_TESTING_STRATEGY** module, software release does not end when deployment finishes. Once a new version receives traffic or begins processing live data, teams must watch signals indicating whether the system is operating properly, whether risk requires containment, or whether an incident demands recovery. Without predefining stop, rollback, and recovery conditions, decisions are often delayed, inconsistent, or driven by gut feel under rising incident pressure.

A **stop signal** is a predefined condition indicating that release progression must halt, traffic increases must stop, or an operation must pause for evaluation. **Rollback** restores a version, configuration, or deployment state to a prior known-safe state when reverting remains compatible and feasible. **Recovery** is the set of actions restoring the service, data, and business operations to an acceptably operable state; recovery may require rollback, a forward fix, data restore, or compensating transactions.

These three actions are related yet not synonymous. Halting a rollout may suffice to prevent impact from spreading while investigating. Rollback may restore the application yet fail to undo transactions or altered data automatically. Recovery may require keeping the new version and fixing forward if schemas or data cannot safely revert.

This lesson guides teams on defining technical and business stop signals, setting thresholds and observation windows, choosing between rollback and recovery, assigning decision authority, preparing runbooks, testing plan readiness, and recording post-incident evidence. The goal is to enable fast, controlled responses that limit user impact and preserve data integrity.

## 1. Distinguishing Stop, Rollback, and Recovery

### 1.1. Stop / Halt

Stopping prevents a subsequent step or restricts ongoing activity to prevent escalating risk. Depending on the situation, stopping may mean:

- Halting promotion to the next environment.
- Stopping canary traffic percentage increases.
- Pausing rollout across remaining instances.
- Disabling a designed feature flag or kill switch.
- Pausing a job, consumer, or scheduler causing side effects.
- Rejecting a new class of requests or transactions.
- Halting a migration before an irreversible step.
- Pausing a release process to verify evidence.

Stopping does not necessarily return the system to a prior state. It primarily prevents conditions from worsening and buys time to evaluate. For instance, if a canary's error rate breaches a threshold, halting traffic expansion caps user exposure while the team identifies the root cause.

Clearly define stop scope. Halting the entire system can cause broader disruption than stopping one feature, consumer, or deployment region.

### 1.2. Rollback

Rollback reverts a component to a previous version or configuration. Examples:

- Redeploying the previous image digest.
- Switching traffic back to the blue environment.
- Restoring a known-stable configuration.
- Toggling off the new feature's flag.
- Aborting an in-progress rollout and keeping old instances serving.

Rollback works when the prior version remains compatible with current data, protocols, and running components. It may be unsafe if the new version altered schemas incompatibly, wrote new data the old version cannot read, or triggered side effects in external systems.

Application rollback does not automatically roll back databases, messages, financial transactions, sent emails, or external actions. Those side effects require separate handling plans.

### 1.3. Recovery

Recovery aims to return the service and business operations to an acceptable state after failure. Depending on the incident, recovery may involve:

- Application or configuration rollback.
- Forward fix via a new patch release.
- Database or file restore from backup/snapshot.
- Event replay or queue reprocessing.
- Compensating transactions to correct side effects.
- Reconciling and repairing corrupted records.
- Failing over traffic to a backup region or cluster.
- Restoring secrets, certificates, or access permissions.
- Re-enabling the service after confirming safe conditions.

Recovery focuses on the end outcome: operational service, consistent data, and controlled business workflows. It may take more steps than rollback and does not necessarily revert to the exact old version.

### 1.4. Quick Comparison

| Action | Core Question | Purpose | Example |
|---|---|---|---|
| Stop | Do we need to prevent the next step or halt spreading impact? | Cap risk | Halt canary at 10% traffic |
| Rollback | Can we safely return to the prior version/config? | Remove faulty change | Redeploy prior image digest |
| Recovery | What is needed to return service and data to an acceptable state? | Restore operations | Restore, replay, or compensating transactions |

Typically the sequence is detecting signals, halting expansion, assessing, then rolling back or recovering. However, for incidents actively causing harm or data loss, trigger emergency response procedures per designated authority.

## 2. Identifying Signals That Require Stopping

### 2.1. Technical Signals

Technical signals showing a deployment degrades operational capability include:

- Abnormal spike in request error rates.
- p95 or p99 latency breaching approved thresholds.
- Rising timeout or retry rates.
- Crashes, restarts, or unready containers.
- CPU, RAM, connection pools, or disk nearing exhaustion.
- Rapidly growing queue backlogs or consumers falling behind.
- Rising database replication lag or transaction errors.
- Repeated liveness/readiness failures.
- Deployment failure rates or unhealthy instances exceeding thresholds.
- Abnormal network errors, DNS issues, or TLS handshake failures.
- Uncontrolled growth in threads, file handles, or connections.

Not every metric anomaly warrants rollback. Tie signals to impact, baselines, and agreed thresholds. A brief warm-up spike differs from a sustained trend harming users.

### 2.2. Business Signals

A release can show normal technical metrics while producing wrong business outcomes. Signals to watch include:

- Drop in payment success rate.
- Rise in duplicate transactions or wrong amounts.
- Orders failing to transition states as expected.
- Negative or mismatched inventory.
- Abnormal rates of refunds, cancellations, or rejections.
- Lost, corrupted, or inconsistent data.
- Disrupted approval or reconciliation workflows.
- Sharp spike in support requests.
- Core user journeys unable to complete.

Business metrics require clear definitions and reliable data sources. For instance, payment success rate must specify denominator, transaction types, and retry handling.

### 2.3. Security, Privacy, and Compliance Signals

Certain signals must trigger immediate stop or escalation per policy, even when affected user counts remain unclear:

- Users accessing data outside their permissions.
- Exposed secrets, tokens, or sensitive data.
- Bypassed authentication or authorization.
- Mandatory actions missing from audit logs.
- Encryption or certificate verification malfunctioning.
- Signs of vulnerability exploitation or unauthorized access.
- Data stored or transmitted outside permitted boundaries.
- A workflow violating legal requirements or mandatory policies.

Route these signals to security, privacy, or compliance teams per procedure. Never wait for full statistics before containing impact when policy mandates immediate action.

### 2.4. User and Operational Signals

Other signal sources include:

- Sudden surge in support tickets.
- Reports from customers or operations staff.
- Synthetic monitoring failures.
- Alerts from observability systems.
- On-call personnel spotting anomalous behavior.
- Partners reporting integration failures.
- Business dashboards showing abnormal trends.
- Similar incidents appearing across multiple regions or user cohorts.

A single report does not always establish root cause, yet can signal a need to investigate or trigger protective thresholds. Establish intake channels and verification rules.

### 2.5. Signals Regarding Evidence Quality Itself

Sometimes promotion must stop because safe verification is no longer possible:

- Critical monitoring or alerting stops working.
- Unable to identify which version is serving.
- Artifact digest mismatches the tested build.
- Missing logs or traces for critical journeys.
- Mandatory tests blocked or invalid.
- Measurement data source lost or skewed.
- Unable to determine change impact scope.

Lacking evidence does not prove the product is faulty, yet can leave release decisions unfounded. When mandatory criteria remain unverified, pause the corresponding gate or require an authorized exception decision.

## 3. Defining Actionable Stop Thresholds

### 3.1. Set Thresholds Before Deployment

Each signal needs:

- Tracked metric or event.
- Data source.
- Baseline or normal level.
- Warning threshold and stop threshold.
- Time window.
- Minimum sample count where applicable.
- Applicable scope: system-wide, single region, single tenant, or canary.
- Person or system responsible for acting.
- Action when threshold breaches.

For example, "high latency" is too vague. Define "p95 end-to-end latency of checkout flow exceeds approved threshold for 5 consecutive minutes with minimum request volume, compared to same-traffic baseline." Specific thresholds must derive from SLOs and system traits rather than copying a generic number across services.

### 3.2. Use Both Absolute and Relative Thresholds

- **Absolute thresholds:** value exceeds a defined limit, e.g., error rate above permitted level.
- **Relative thresholds:** shift from baseline, e.g., error rate multiplying compared to control group.
- **Business thresholds:** count of bad transactions, inconsistent records, or drop in completion rate.
- **Policy thresholds:** security events or violations requiring mandatory escalation.

Relative thresholds help when load and traffic fluctuate hourly. Absolute thresholds are essential for safety limits or SLOs. Combine them to cut false alarms without missing severe incidents.

### 3.3. Choose Observation Windows and Sample Counts

Metrics fluctuate naturally. Stopping on one sample risks overreacting; waiting too long lets impact spread.

Define:

- Short and long measurement windows if applicable.
- Minimum sample counts.
- Consecutive breach duration.
- Handling low traffic.
- Handling startup or warm-up spikes.
- Immediate stop conditions requiring no window wait.

For data or security incidents, a single verified event can justify immediate stop. Never apply long averaging windows that delay response to high-consequence signals.

### 3.4. Distinguish Alerting, Investigating, and Stopping

Three tiers can be established:

| Tier | Meaning | Action |
|---|---|---|
| Warning | Baseline drift detected without crossing stop condition | Monitor, verify, and raise observation cadence |
| Investigate | Potential impact or unclear evidence | Halt expansion, triage rapidly, cross-check |
| Stop / Abort | Stop condition breached or mandatory event occurred | Halt rollout/traffic/activity and trigger response process |

Tier names may vary by organization. What matters is each tier having clear actions, recipients, and response times.

### 3.5. Avoid Flapping Thresholds

If automation repeatedly stops and resumes rollout as a metric oscillates around a threshold, decisions destabilize. Use:

- Hysteresis: separate thresholds to stop versus resume.
- Cooldown: waiting period before re-evaluating.
- Minimum sample counts.
- Sustained recovery criteria over a window.
- Manual decisions for high-risk signals.

For example, halt when error rate crosses threshold A; consider resuming only after the metric stays below a lower threshold B for a stable window. Thresholds must be tailored to real system behavior.

## 4. Determining When to Halt Rollout or Operations

### 4.1. Halting Canary Traffic Increases

In a canary, the new version serves only a fraction of traffic. When anomalies appear:

1. Stop raising traffic percentage.
2. Hold or reduce traffic per policy.
3. Compare canary metrics and traces against baseline or old version.
4. Inspect technical and business metrics.
5. Decide whether to continue observing, roll back, or recover.

Do not wait for full rollout before evaluating. Canary is valuable only when capable of bounding impact and supplying comparative data.

### 4.2. Halting Multi-Instance Rollouts

In rolling deployments, if some new instances fail:

- Stop deploying remaining instances.
- Check whether old instances remain healthy.
- Check whether traffic already routed to new instances.
- Determine migration and shared-data state.
- Evaluate partial or full rollback feasibility.
- Preserve version and timestamp evidence.

While old and new instances both serve, evaluate schema, cache, message, and session compatibility before shifting traffic.

### 4.3. Disabling Features via Feature Flags or Kill Switches

Feature flags offer rapid mitigation if:

- The flag is designed to toggle off safely.
- Disabled behavior has been tested.
- Disabling does not leave data stranded mid-state.
- It can target per tenant, region, or user group.
- Changes are logged and owned.

Kill switches are not a universal cure. If a bug sits in background data pipelines or side effects already fired, turning off the UI may not stop backend processing. Target the right component and data path.

### 4.4. Stopping Jobs, Consumers, or Migrations

For background tasks:

- Stop consumers if generating bad data or duplicate side effects.
- Pause schedulers if recurring jobs overload systems or corrupt states.
- Stop migrations at safe checkpoints when possible.
- Preserve queues and offsets to avoid losing event trails.
- Identify in-flight versus unprocessed messages.
- Verify idempotency before restarting.

Never purge queues or reset offsets to "clean up" an incident before understanding impact. Doing so can cause data loss or duplicate processing.

### 4.5. Halting the Entire System When Necessary

A full service shutdown may be required when continuing operation causes data loss, security breaches, or greater harm. However, evaluate:

- Can one feature or region be isolated instead?
- Should endpoints remain read-only?
- Must dependent services stop in order?
- What is the impact on in-flight transactions?
- What notice will users receive?
- Can data and evidence be preserved?
- What conditions permit restart?

Full shutdown decisions must follow defined authority and runbooks.

## 5. Deciding Between Rollback and Forward Fix

### 5.1. When Rollback Is Usually Appropriate

Rollback fits when:

- The prior version was verified stable.
- Prior artifacts remain available and deployable accurately.
- Schemas and data remain compatible.
- The new change is the likely cause.
- Rollback reduces impact faster than a hotfix.
- Dependencies and protocols have not shifted incompatibly.

Verify old artifact digests or immutable versions rather than mutable tags.

### 5.2. When Rollback May Be Unsafe

Never roll back mechanically if:

- Migrations dropped or transformed data into formats unreadable by old code.
- The new version emitted events or messages old consumers cannot parse.
- External payments, refunds, or notifications already occurred.
- Schemas changed incompatibly.
- Secrets, certificates, or endpoints rotated.
- Rollback reintroduces a known security vulnerability.
- The old version is incompatible with current dependent services.

In such cases, forward fix, compatibility mode, or data recovery may be safer.

### 5.3. Forward Fix

Forward fix deploys a subsequent patch instead of reverting to the old version. Choose it when:

- Data or schemas already moved to a new state.
- The old version is incompatible.
- The defect can be fixed fast and verified adequately.
- Rollback risks causing greater data corruption.
- An already-deployed foundational change must stay.

Forward fixes still require discipline: halt rollout if needed, verify artifacts, check scope, prepare rollback/recovery for the fix itself, and monitor post-deployment.

### 5.4. Decision Rules

| Condition | Path to Consider |
|---|---|
| Old artifact compatible, known stable, safe rollback | Rollback may be preferred |
| Schema/data changed incompatibly | Evaluate forward fix or data recovery |
| External side effects occurred | Require reconciliation or compensating transactions; code rollback alone insufficient |
| Fault isolated to a feature with safe kill switch | Disable feature to bound impact, then investigate |
| Root cause unclear while impact rises | Halt expansion, isolate, and collect evidence before next move |
| Ongoing security or data incident | Trigger specialist process and immediate containment |

This table guides discussion. Final decisions must rest on the specific system's architecture, data, authority, and runbooks.

## 6. Planning Data and Business Recovery

### 6.1. Separating Service Recovery from Data Recovery

A service may be back online while data remains wrong. For instance, a payment API returns normal responses post-rollback, yet duplicate transactions created during the incident still require reconciliation.

Plans must address separately:

- Restoring service availability.
- Restoring or repairing data.
- Handling in-flight transactions.
- Replaying or discarding events per rules.
- Restoring permissions and configurations.
- Verifying external system side effects.
- Notifying and supporting affected users.

### 6.2. Backups, Snapshots, and Recovery Points

Before changes carrying data risk, confirm:

- Latest backup and its success status.
- Suitable snapshots or checkpoints.
- Creation timestamp and data scope.
- Integrity verification method.
- Access permissions and storage location.
- Time required to restore.
- Ability to restore into an isolated environment for pre-verification.

Untested backups are not reliable proof of recoverability when needed. Test restore procedures periodically.

### 6.3. RPO and RTO

Two common objectives in recovery planning:

- **RPO (Recovery Point Objective):** maximum tolerable data loss measured in time during a recovery scenario.
- **RTO (Recovery Time Objective):** target duration to restore service or operations to a defined level.

For example, an RPO of 15 minutes means the organization aims to cap data loss at up to 15 minutes per agreed measurement. An RTO of 2 hours is the target service restoration time. These targets require confirmation from business and operations owners; they are not automatic guarantees provided by backup tools.

Define RTO scope: entire system, one critical function, or minimum viable service level.

### 6.4. Restoring and Checking Consistency

During restore:

1. Identify recovery point and data scope.
2. Isolate write sources if necessary to prevent new writes into restoring state.
3. Execute restore per runbook.
4. Check schemas, constraints, and relationships.
5. Reconcile row counts, aggregate totals, or checksums.
6. Identify data generated after the backup point.
7. Replay or apply compensating steps per rules.
8. Confirm with data owners before reopening writes.

Never reopen write traffic solely because the database started cleanly. Verify data and dependencies.

### 6.5. Compensating Transactions and Reconciliation

For side effects that cannot be deleted or rolled back directly, compensating actions may be required:

- Cancel or refund transactions per financial procedures.
- Emit adjustment events.
- Correct order or inventory states.
- Send corrective notifications.
- Reconcile with providers or partners.
- Flag records for manual handling.

Compensating transactions must be idempotent or guarded against duplicate execution. Retain links between original actions, compensating actions, and rationale.

## 7. Preparing Stop, Rollback, and Recovery Runbooks

### 7.1. Minimum Runbook Contents

A runbook should include:

- Service, component, and environment names.
- Trigger signals and thresholds.
- Scope eligible for stopping or isolating.
- Detector, coordinator, and decision authority.
- Verified commands or operations.
- Prior-version artifacts or configurations.
- Dependencies and execution order.
- How to preserve logs, traces, and data.
- Rollback or forward-fix procedures.
- Restore/reconcile procedures if applicable.
- Success verification conditions.
- Conditions for reopening traffic or jobs.
- Notification and escalation channels.
- Fallback steps if the runbook fails.

Runbooks must be system-specific. Never execute unverified illustrative commands on production.

### 7.2. Defining Roles and Decision Authority

Responsibilities can be assigned as:

| Role | Responsibility |
|---|---|
| Incident commander / Release owner | Coordinates, decides within authority, and maintains communications |
| On-call / Operations | Executes containment, rollout, rollback, and recovery |
| Developer / Service owner | Analyzes defects, version compatibility, and fix options |
| DBA / Data owner | Evaluates backups, restores, migrations, and consistency |
| QA / Test lead | Supplies evidence, verifies behavior, and tests post-recovery |
| Security / Privacy | Handles security signals, sensitive data, and compliance duties |
| Product / Business owner | Evaluates business impact and accepts risk within authority |
| Communications / Support | Updates users and stakeholders |

In urgent incidents, coordinators must hold pre-approved authority to trigger containment without hunting down multiple approvers per command. Rollback, restore, and data modification permissions must be established upfront.

### 7.3. Preparing Artifacts and Configs Prior to Release

Keep ready:

- Digests of current and previous artifacts.
- Manifests and release metadata.
- Versioned configurations.
- Secure secret references.
- Migration scripts and compatibility states.
- Reviewed runbooks.
- Backup/snapshot references.
- Dependency lists and owners.
- Post-rollback smoke tests.
- Dashboards and alerts to watch.

Do not wait until an incident to hunt for old artifacts or discover the prior version was purged from the registry.

### 7.4. Defining Recovery Completion Conditions

Recovery finishes only when criteria are verified, such as:

- Service ready and error rate back within thresholds.
- Core business journeys functioning.
- Data and transactions reconciled.
- Queues free of abnormal backlogs or covered by handling plans.
- No ongoing unintended side effects.
- Monitoring and alerts operational.
- Service and business owners confirm operational level.
- Residual risks and follow-up actions recorded.

Never declare recovery complete solely because deployment succeeded or pods report healthy.

## 8. Response Workflow from Detection to Recovery

### 8.1. Handling Steps

An overview workflow:

1. **Detection:** alert, test, monitoring, or user report triggers signal.
2. **Rapid verification:** inspect data source, scope, and potential impact.
3. **Containment:** halt rollout, shed traffic, disable feature, or stop jobs per runbook.
4. **Coordination:** designate incident commander, owners, and communication channel.
5. **Option assessment:** rollback, forward fix, restore, or compensating transactions.
6. **Execution:** follow defined order, permissions, and checkpoints.
7. **Verification:** smoke, functional, data integrity, and monitoring checks.
8. **Controlled reopening:** step up traffic or re-enable jobs gradually.
9. **Observation:** watch over defined window and metrics.
10. **Closure and learning:** document timeline, evidence, root cause, and preventive actions.

### 8.2. Decision Flowchart

~~~mermaid
flowchart TD
    A[Detect anomalous signal] --> B{Is signal valid or requiring immediate action?}
    B -- Unclear --> C[Halt expansion and verify data]
    C --> D{Risk of ongoing impact?}
    B -- Yes --> D
    D -- Yes --> E[Containment: halt traffic, flag, job, or rollout]
    D -- No --> F[Monitor and investigate within bounds]
    E --> G{Is rollback safe and compatible?}
    G -- Yes --> H[Roll back per runbook]
    G -- No --> I[Forward fix / Restore / Compensation]
    H --> J[Verify service and data]
    I --> J
    J --> K{Recovery criteria met?}
    K -- No --> L[Continue recovery or escalate]
    L --> J
    K -- Yes --> M[Reopen under control and monitor]
    M --> N[Close incident and improve]
~~~

This flowchart is a high-level guide. Security, safety, or data-loss incidents may require specialized workflows and immediate stops per policy.

### 8.3. Preserving Evidence During Handling

During containment, never delete logs, purge queues, or overwrite diagnostic data without preserving evidence first. Capture:

- Release ID, build, and artifact digest.
- Detection time and timeline.
- Metrics before, during, and after the incident.
- Logs, traces, events, and correlation IDs.
- Affected users, tenants, or transactions.
- Actions taken and actors.
- Outcomes of rollback, restore, or compensation.
- Assumptions and unverified details.

Evidence preservation must comply with security and privacy policies. Never copy secrets or personal data into unauthorized channels.

## 9. Testing and Rehearsing Plans

### 9.1. Testing Rollback Before It Is Needed

A plan existing only on paper is insufficient. Verify:

- Can the exact prior artifact be retrieved?
- How long does actual rollback take?
- Does traffic route back to the old version properly?
- Is the old version compatible with schemas and messages?
- Do health, smoke, and core journeys pass post-rollback?
- Do any side effects persist?
- Who holds permissions and can execute within required timeframes?

Test in suitable environments and note limitations. You do not need to trigger production outages to prove runbooks work.

### 9.2. Rehearsing Restores and Data Recovery

Periodically run test restores in isolated environments:

- Select backup or snapshot.
- Execute restore per runbook.
- Measure actual duration.
- Verify integrity and reconciliation.
- Check RPO/RTO targets.
- Test replay or compensation where appropriate.
- Log defects and update documentation.

Successful backups do not guarantee successful restores. Restore tests are essential evidence of recoverability.

### 9.3. Tabletop Exercises

Tabletops are scenario-based drills where roles walk through decisions together without necessarily acting on live systems.

Scenarios can include:

- Canary error rate spike.
- Duplicate payment recording.
- Mid-execution migration failure.
- Exposed secret.
- Database losing write capability.
- Rapid queue backlog growth.
- Monitoring telemetry dropout during rollout.

Evaluate alert recipients, decision authority, runbook discoverability, communications, and decision logging.

### 9.4. Drill Evaluation Criteria

- Signals detected accurately and fast enough.
- Accountable owners identified.
- Stop/rollback/recovery decisions appropriate.
- Operations executable with existing permissions.
- Data and evidence preserved.
- Target RTO/RPO verified.
- Recovery verified against clear criteria.
- Notifications and status updates executed.
- Lessons converted into owned, time-bound action items.

## 10. Scenario-Based Integrated Examples

### 10.1. Canary Raises Checkout Errors

**Scenario:** the new version takes 10% traffic. Checkout error rate crosses threshold over the defined window; old version remains stable.

**Actions:**

1. Stop increasing traffic.
2. Compare canary metrics and traces against baseline.
3. Confirm errors correlate with the new release.
4. If old artifact is compatible and rollback is safe, route traffic back to the old version.
5. Run smoke and checkout journeys on the old version.
6. Monitor error rates and pending transactions.

**Completion evidence:** exact old version serving, error rate back within thresholds, business journeys passing, and zero traffic reaching the faulty version outside controlled testing.

### 10.2. Duplicate Payment Transactions Created

**Scenario:** post-deployment, client retries create two transactions for the same order.

**Actions:**

1. Halt or cap the faulty retry path via safe mechanisms.
2. Consider disabling the affected payment method or feature.
3. Preserve logs, idempotency keys, transaction IDs, and provider references.
4. Reconcile transaction counts with the provider.
5. Roll back code if compatible, or deploy forward fix if schemas/data changed.
6. Handle duplicate transactions through approved refund/void procedures.
7. Test idempotency and regression before reopening.

**Completion evidence:** transaction counts reconciled, compensating transactions linked, duplicates no longer reproduced in testing, and monitoring tracks the signal.

### 10.3. Migration Fails Midway

**Scenario:** migration transformed part of the data then halted on a constraint error.

**Actions:**

1. Stop jobs or deployments continuing to write into inconsistent state.
2. Identify checkpoint and range of migrated records.
3. Do not rerun migration blindly without confirming idempotency.
4. Inspect backups, snapshots, and restore capability.
5. Choose resume, forward repair, or restore per migration design.
6. Reconcile counts, relationships, and data values.
7. Reopen writes only when the data owner confirms.

**Completion evidence:** clear migration state, reconciled data, zero unexpected intermediate records, and application compatible with schema.

### 10.4. Unauthorized Data Access Detected

**Scenario:** tenant A users can read tenant B data.

**Actions:**

1. Trigger security/privacy channel and immediate containment.
2. Disable or restrict affected endpoints/features if safe to do so.
3. Preserve audit logs, requests, and account scope.
4. Determine timeframe, data, and potentially affected tenants.
5. Deploy fix and verify permissions across a tenant matrix.
6. Evaluate notification obligations per policy.
7. Reopen only when security and service owners confirm conditions.

**Completion evidence:** unauthorized access checks fail as expected, legitimate permissions work, logs/audits verified, and affected-data procedures executed.

## 11. Post-Recovery Monitoring and Improvement

### 11.1. Verifying Stability After Reopening

Once service recovers, do not stop monitoring immediately. Set an observation window based on traffic and business cycles:

- Error rate and latency stable.
- Transaction completion rate back to baseline.
- Queue backlog draining as planned.
- No new data errors emerging.
- Resources not continuing abnormal growth.
- Alerts and dashboards functioning.
- No instances or consumers running the wrong version.

For daily or weekly business cycles, also verify jobs that do not run immediately upon reopening.

### 11.2. Post-Incident Review

After the incident, record:

- Timeline and initial signal.
- Impact on users, data, and business.
- Direct cause and contributing factors.
- Why signals did or did not detect early enough.
- Stop, rollback, and recovery decisions.
- Containment and restoration durations.
- Evidence and limitations.
- What worked well and what fell short.
- Action items, owners, and deadlines.

Focus on improving systems, processes, and detection; avoid blaming individuals without thorough analysis.

### 11.3. Updating Plans

Post-review, update:

- Alert thresholds and windows.
- Canary analysis and quality gates.
- Runbooks and access permissions.
- Backup/restore plans.
- Schema compatibility and migration processes.
- Feature flags and kill switches.
- Post-rollback/recovery smoke tests.
- Dashboards and mandatory evidence.
- Next drill scenarios.

Plans must be versioned and reviewed whenever architecture, vendors, data, or release workflows change.

## 12. Common Mistakes

1. **Defining rollback without stop signals:** teams detect trouble yet do not know when to stop expanding.
2. **Using one threshold across all services:** ignores baselines, SLOs, and business traits.
3. **Waiting too long to verify severe incidents:** spreads impact despite mandatory trigger signals.
4. **Automated rollback without compatibility checks:** old code may fail to read new schemas or messages.
5. **Assuming code rollback undoes everything:** ignores transactions, events, and external side effects.
6. **Lacking a forward-fix path:** leaving teams stuck when rollback is unsafe.
7. **Backups never restore-tested:** zero proof of recovery capability.
8. **Not defining RPO/RTO:** unknown tolerable data loss and downtime bounds.
9. **Runbooks missing owners or permissions:** incidents stall over who is allowed to act.
10. **Disabling features without stopping backend jobs:** side effects keep running.
11. **Purging queues or data for quick relief:** destroys evidence or causes data loss.
12. **Reopening traffic immediately after rollback deploy:** skips verifying data, journeys, and metrics.
13. **Failing to preserve timelines and evidence:** hampers root-cause analysis and post-incident obligations.
14. **Never rehearsing:** missing runbook steps or permissions surface only during real outages.
15. **Closing incidents when service reports healthy:** overlooks unreconciled data or unfinished jobs.

## 13. Checklist for Defining Planned Stop, Rollback, or Recovery Signals

- [ ] Technical, business, security, and operational signals are defined.
- [ ] Each signal has a data source, baseline, thresholds, and observation window.
- [ ] Immediate stop conditions exist for critical data, security, or safety events.
- [ ] Warning, investigate, and stop tiers have clear actions and owners.
- [ ] Mechanisms exist to halt rollout, shed traffic, toggle flags, or stop jobs.
- [ ] Prior-version artifacts and configurations are retrievable.
- [ ] Schema, data, message, and dependency compatibility are assessed before rollback.
- [ ] Forward-fix option exists when rollback is unsafe.
- [ ] Restore, replay, reconciliation, or compensation plans are defined where needed.
- [ ] Backups/snapshots have restore and integrity verification.
- [ ] RPO, RTO, and recovery scope are confirmed by owners.
- [ ] Runbooks cover sequence, permissions, owners, contacts, and completion criteria.
- [ ] Evidence, logs, traces, and data states are preserved.
- [ ] Recovery is verified via smoke, business, data, and monitoring checks.
- [ ] Traffic or jobs reopen incrementally with an observation window.
- [ ] Post-incident reviews produce owned, time-bound action items.
- [ ] Rollback, restore, and runbooks are rehearsed periodically.

Predefining stop signals, rollback conditions, and recovery plans enables teams to control risk the moment a release shows anomalies. When thresholds, decision authority, compatibility, data plans, and verification criteria are clearly prepared, teams can bound impact, restore service safely, and make evidence-based decisions rather than improvising mid-incident.
