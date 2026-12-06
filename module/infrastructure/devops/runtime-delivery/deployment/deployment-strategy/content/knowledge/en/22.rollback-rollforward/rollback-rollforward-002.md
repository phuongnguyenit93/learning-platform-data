# Defining Rollback Triggers and Decision Authority

> **Chapter:** Rollback and Roll-forward  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practicing traffic shifting, health checking, release observation, ensuring data compatibility, and rolling back on Kubernetes or cloud.

When a release shows signs of causing an incident, operations teams must decide quickly: continue observing, pause the rollout, shift traffic back to the previous version, or fix the bug with a roll-forward release. Deciding too slowly can widen the blast radius; deciding too hastily can cause data loss, create duplicate transactions, or leave the system unrecoverable.

A reliable process requires two things defined in advance: **which signals are sufficient to trigger action** and **who holds decision-making authority at each level**. Signals must combine technical metrics, SLOs, business data, security, release correlation, and evidence of rollback feasibility. Authority must be clearly divided among automation, on-call engineers, service owners, incident commanders, database owners, and business owners.

After this lesson, learners will be able to:

- Distinguish pause, abort, rollback, roll-forward, and mitigation.
- Define trigger signals based on SLOs, error budgets, health, business invariants, and security.
- Distinguish release-induced regressions from dependency failures or external load spikes.
- Design thresholds, observation windows, severity levels, and blast radius limits.
- Define who has authority to stop a rollout, trigger automated rollback, approve roll-forward, and authorize data recovery.
- Design break-glass permissions and escalation mechanisms when an authorized decision-maker is unresponsive.
- Record evidence, rationale, decision-maker, and outcomes for each action.
- Rehearse decision paths for Rolling Update, Blue-Green, Canary, and Recreate.

## 1. Distinguishing actions when a release encounters an issue

Actions are often lumped together under "rollback," yet they serve different purposes and carry different impacts.

| Action | Meaning | When to use |
|---|---|---|
| `PAUSE` | Stop increasing traffic or adding replicas/campaign waves | More evidence is needed, metrics are missing, or warnings appear |
| `ABORT` | Terminate the current rollout and do not promote the candidate | Candidate fails release criteria or hits a hard failure |
| `ROLLBACK` | Return traffic/artifact to a previously known-good version | Regression caused by the release and previous version remains compatible |
| `ROLL-FORWARD` | Release a new fix or compensating migration to bring the system to a valid state | Rollback is unsafe, infeasible, or does not fix altered data |
| `MITIGATE` | Reduce impact without changing versions, e.g., disable a feature flag or cap traffic | Need fast incident containment while preparing a fix |
| `RESTORE` | Restore data from backup/snapshot or point-in-time recovery | Data is corrupted/lost and must be recovered within RPO/RTO |

Pause is usually the lowest-risk action when evidence is still insufficient. Rollback is a production change with its own impact; it requires verifying compatibility, state, and side effects. Roll-forward does not mean continuing a rollout as normal: it is a controlled fix with fresh gates and verification.

### 1.1. Why separate decisions?

For example, a candidate increases p99 latency without corrupting data:

- Pause prevents further traffic increase.
- Mitigation can reduce concurrency or disable a new feature.
- Rollback shifts traffic back to the previous version if code/schema remain compatible.
- Roll-forward may be appropriate if a migration already broke compatibility and the old version cannot run against the current schema.

A single "rollback" button cannot safely represent all of these options.

### 1.2. Deciding along two axes

Evaluate separately:

1. **Impact level:** severity, number of affected users/tenants/regions, rate of spread, and nature of the data.
2. **Reversibility:** whether the previous version can run with the current schema/config/messages; whether committed operations can be undone; whether verified backups/restores exist.

A severe incident where rollback is unsafe still requires immediate mitigation and a roll-forward/restore plan. Never assume the "previous version" is always the safe option.

## 2. Signals that can trigger a rollback

No single metric fits every service. Signals must be selected based on SLOs, business risk, and architectural characteristics.

### 2.1. Availability and request error signals

- 5xx/timeout rate exceeds a hard limit.
- Request success rate drops below SLO or burn rate consumes error budget too rapidly.
- Widespread readiness failures, Pod crash loops, or continuous process restarts.
- Increased request resets, connection refused, or upstream unavailable errors after release.
- A critical endpoint loses availability even while overall health appears green.

You must distinguish candidate-caused errors from gateway, network, dependency, or traffic-spike failures. If stable and candidate fail at the same rate, rolling back the candidate may not solve the root cause.

### 2.2. Latency and saturation signals

- p95/p99 exceeds SLO or jumps sharply compared to the stable cohort.
- CPU, memory, thread pools, connection pools, or disk I/O hit limits.
- Queue lag, consumer backlog, or retry rates grow uncontrollably.
- Database lock waits, deadlocks, query amplification, or replication lag increase after release.
- Autoscaling cannot keep up, Pods remain pending, or node capacity is exhausted.

An isolated latency increase may come from unexpected load. Cross-check offered load, throughput, dependency latency, and candidate/stable comparisons. If the candidate increases queries per request, that is stronger evidence than an aggregate CPU chart.

### 2.3. Business and data integrity signals

These signals usually carry high priority even when the number of affected requests is small:

- Payment recorded as successful while the provider declined it or has no matching transaction.
- Orders, inventory, or balances updated in duplicate or lost.
- A critical invariant is violated, such as unbalanced debit/credit totals.
- Rate of duplicate transactions, orphan records, or invalid states exceeds thresholds.
- A migration renders data unreadable/unwritable by running versions.
- New events/messages cause old consumers to perform incorrect side effects.

Do not wait for the overall error rate to breach a threshold once a serious integrity error is confirmed. A single corrupted financial transaction can outweigh thousands of successful requests.

### 2.4. Security and compliance signals

- Authorization bypass, data exposure, or cross-tenant access detected.
- Secrets/tokens logged or returned to clients.
- Changes disable audit trails or encryption controls.
- A dependency/artifact is found to have a critical actively exploited vulnerability.
- Compliance or data residency policies are violated.

Security incidents may require immediately isolating traffic/features, preserving evidence, and coordinating with the incident commander/security owner. Rolling back a binary does not automatically delete accessed data or remediate exposed credentials; separate containment and remediation are required.

### 2.5. Recoverability and operational signals

- Rollout fails to reach readiness within the defined deadline.
- Health gates lack data or telemetry remains stale for an extended period.
- Candidate increases restarts, OOMs, failed probes, or deployment timeouts.
- Control plane, traffic router, or migration job is in an indeterminate state.
- Unable to confirm which version is receiving traffic or which schema version has been applied.

Missing telemetry does not mean the candidate is healthy. If safety cannot be evaluated, transition to `HOLD`/`INCONCLUSIVE`, stop promotion, and restore observability before continuing.

## 3. Combining absolute thresholds and baseline comparisons

### 3.1. Absolute thresholds

An absolute threshold is a non-negotiable limit derived from SLOs, capacity, business invariants, or security policies. Illustrative examples:

| Metric | Illustrative threshold | Suggested action |
|---|---|---|
| API 5xx rate | Over 1% for 5 minutes with sufficient samples | Pause; roll back if tied to candidate and regression is confirmed |
| p99 latency | Over 800 ms across 2 windows | Hold/pause and investigate saturation |
| Payment integrity violation | Any verified event | Abort/contain immediately, escalate incident |
| Pod OOM/restart | Exceeds defined candidate limit | Pause rollout, inspect memory profile |
| Queue lag | Rising continuously and breaching processing SLA | Reduce rollout/consumer load, investigate downstream |

Numbers are illustrative to show how policies are expressed. Real thresholds must be derived from each service's SLO, traffic, workload, and risk tolerance.

### 3.2. Baseline/stable comparison thresholds

Relative thresholds detect regressions before hitting hard limits. Examples:

- Candidate error rate exceeds stable by 0.2 percentage points.
- Candidate p95 rises more than 20% above stable over the same period.
- Candidate uses more than 25% more database queries per request.
- Business success rate drops below allowable variance compared to the stable cohort.

Comparisons must use matching cohorts across region, endpoint, tenant, request mix, and time. If candidate and stable share a dependency, a fault can spill across both groups and obscure root-cause attribution.

### 3.3. Minimum samples and confidence

Do not roll back merely because a rate fluctuates wildly over a handful of requests, unless it is a critical event like data corruption or a security breach. Set a minimum sample count per metric; below that count, the result is `INCONCLUSIVE`, not `PASS`.

For error rates/business success, consider confidence intervals. For latency, use appropriate percentiles/distributions. Never interpret "no statistically significant difference observed" as "candidate is safe" when sample size is still small.

### 3.4. Combination rules

- A single verified hard safety event can trigger immediate abort/containment (OR logic).
- Promotion is allowed only when all required gates pass (AND logic).
- Relative regressions require a sufficiently large delta and trustworthy data.
- Persistent warnings can transition into a Hold.
- Missing telemetry or invalid baselines must never count as Pass.

## 4. Severity and action matrix

Severity must tie to real impact, not just dashboard colors.

| Level | Examples | Initial action | Next decision |
|---|---|---|---|
| SEV-0/Critical | Data exposure, authorization bypass, severe financial discrepancy | Contain/stop affected traffic immediately; page incident response | Incident commander with security/business/data owners decide rollback, roll-forward, or restore |
| SEV-1/High | Core API unavailable, very fast SLO burn, multi-tenant failure | Pause/abort rollout; reduce blast radius | On-call lead/incident commander selects rollback if safe; otherwise mitigation and roll-forward |
| SEV-2/Moderate | Latency/error increase on partial traffic, secondary feature degraded | Hold promotion, hold or reduce canary | Service owner/on-call evaluates more samples and chooses fix/rollback |
| SEV-3/Low | Minor metric warning, no SLO/business impact | Continue observing or extend bake time | Release owner decides promotion once gates pass |
| UNKNOWN | Missing metrics, stale telemetry, unable to determine version/traffic | Hold rollout and restore observability | Incident/release lead assigns verification; no automatic promotion |

Severity levels and thresholds must be defined in the organization's runbooks. The table above is a template for policy design, not a replacement for existing incident procedures.

## 5. Distinguishing release-induced bugs from external incidents

A rollback only helps when the candidate causes or materially contributes to the incident. Check time correlation, impact scope, and control groups.

### 5.1. Evidence supporting a release-induced hypothesis

- Metrics degrade immediately after the candidate starts receiving traffic.
- The candidate cohort performs worse than the stable cohort at the same time.
- Regression concentrates in new endpoints/code paths.
- Logs/traces show new exceptions, queries, or dependency calls.
- Rolling traffic back to stable improves metrics as expected.
- The failure reproduces with the candidate artifact/config.

### 5.2. Evidence supporting an external cause

- Stable and candidate degrade simultaneously.
- A shared dependency experiences an outage or throttling.
- Traffic spikes anomalously across both versions.
- Network/DNS/region outage affects multiple services.
- No matching release change occurred, while errors align with an external event.

### 5.3. When root cause is still unknown

Do not wait for complete root-cause analysis before reducing blast radius. You can pause the rollout, reduce candidate traffic, toggle a feature flag off, or shift traffic to stable if compatible. At the same time, capture logs/traces/metrics before changes destroy evidence.

If the failure is causing severe harm, containment takes precedence over preserving state for investigation. Record timestamps and actions so investigators can reconstruct events.

## 6. Who holds decision authority?

Decision authority must be tiered. One person may hold multiple roles in a small team, yet responsibilities must still be explicit.

### 6.1. Key roles

| Role | Responsibility | Typical authority |
|---|---|---|
| Release owner | Coordinates the release, monitors gates and rollout state | Pause rollout, propose promote/rollback per policy |
| On-call engineer | Detects and responds to incidents directly | Emergency stop rollout/reduce traffic per runbook; trigger escalation |
| Service owner/tech lead | Understands architecture, compatibility, and recoverability | Technical decision on rollback/roll-forward within service scope if delegated |
| Incident commander (IC) | Coordinates incident, assigns tasks, manages timeline | Commands containment and incident actions per authority policy |
| Database/data owner | Evaluates schema, migrations, backups, consistency, and restore | Approves high-risk data/restore operations |
| Security incident lead | Evaluates breach, containment, evidence, and notification duties | Directs security actions per policy |
| Business/product owner | Evaluates business impact, customer impact, and downtime acceptance | Approves business trade-offs or disabling critical capabilities |
| SRE/platform owner | Evaluates infrastructure, routing, capacity, and deployment controllers | Executes/authorizes platform and traffic routing changes |

### 6.2. The detector has authority to stop safely

The on-call engineer or person directly observing an incident needs authority to **pause the rollout and prevent promotion** immediately upon detecting reliable signals. They should never have to wait for a meeting to stop the blast radius from growing.

Automated rollback or broader-impact rollbacks must follow pre-approved policies. For hard safety events, automation may automatically abort/roll back if conditions, scope, and rollback compatibility have already been verified. Complex data/schema or security incidents require escalation to the appropriate owner.

### 6.3. Incident commander coordinates, rather than replacing domain expertise

The IC coordinates decisions, timelines, communications, and escalations. The service owner explains code/traffic impact; the database owner assesses data safety; the security lead evaluates containment; the business owner decides customer trade-offs. The IC ensures a unified decision and clear execution ownership.

For minor incidents that do not require formal IC activation, the on-call lead may act as coordinator per the runbook.

## 7. Decision authority matrix (suggested RACI)

The RACI below is a template. Organizations must substitute real role names and assign a single Accountable person per decision.

| Decision | On-call | Release owner | Service owner | IC | DB/data owner | Security lead | Business owner |
|---|---|---|---|---|---|---|---|
| Pause rollout | R/A per runbook | R | C | I/C | I | I | I |
| Abort candidate before promotion | R | R/A | C | C during incident | I | I | I |
| Roll back compatible binary | R per policy | R | A | C | C if schema/data | C if security | I/C |
| Roll forward code fix | R | R | A | C | C if migration | C if security | C |
| Schema rollback/restore | I/R per runbook | I | C | C | A | C if relevant | C if business impact |
| Data restore/PITR | I | I | C | C | A | C | C (approves business trade-off if needed) |
| Security containment | R | I | C | C | C | A | I/C |
| Accept downtime/disable capability | R/C | C | C | C | C | C | A |
| Resume rollout after incident | R | R | A | C | C | C | C when business impacted |

R = Responsible (executes), A = Accountable (final decision owner), C = Consulted, I = Informed. The table reflects default authority and assigns exactly one A per decision. If an incident charter transfers incident-level A authority to the IC, document the substitute A clearly in the decision record; never leave both service owner and IC as A for the same decision.

## 8. Automation authority and limits

Automation reacts quickly and consistently, but should only execute actions with explicit conditions, bounded scope, and verifiability.

### 8.1. Actions that can be automated

- Pause a campaign when telemetry is missing or minimum sample size is unmet.
- Halt promotion when relative regression breaches thresholds.
- Abort a candidate when a hard guardrail violation is confirmed.
- Roll back Canary traffic to stable if policy has verified compatibility and route rollback is safe.
- Turn off a non-data-destructive feature flag upon hard failure.
- Send alerts and open an incident record with evidence.

### 8.2. Actions requiring humans or delegated domain authority

- Restoring a database from backup/PITR.
- Running a reverse migration with risk of data loss.
- Switching primary databases or changing replication topology.
- Purging queues/messages or replaying non-idempotent side effects.
- Changing access permissions, credentials, or encryption keys during a security incident.
- Accepting downtime or disabling revenue-generating/contract-bound features.

These operations can be automated in mature organizations, provided they have pre-approved runbooks, tests, approval models, and audits; never enable auto-actions just because an API call is available.

### 8.3. Guardrails for auto-rollback

Before permitting auto-rollback, verify:

- The stable artifact is known and still available.
- Schema/config/messages are compatible with stable.
- No irreversible migration has made the old version unable to run.
- The traffic router can shift back within limits.
- Actions are idempotent with concurrency/fencing to prevent two controllers from making conflicting decisions.
- Timeouts, retries, and fallbacks exist if the rollback command fails.
- Notifications, audit records, and an on-call accountable owner exist.

If any critical condition is unknown, automation should `HOLD` and escalate rather than assuming rollback is safe.

## 9. Step-by-step decision workflow

### 9.1. Confirm signals

1. Check whether metrics are fresh and queries/versions match.
2. Confirm sample count, window, and cohort.
3. Compare candidate against stable/historical baseline.
4. Check business invariants and security signals.
5. Determine scope: Pod, version, tenant, region, or whole service.

### 9.2. Limit blast radius

1. Pause rollout/promotion.
2. If needed, reduce candidate traffic or disable a feature flag.
3. Maintain sufficient stable capacity and avoid scaling down the good version.
4. Prevent new jobs/migrations from mutating state further.
5. Record versions, traffic split, schema version, and timestamps.

### 9.3. Evaluate rollback compatibility

- Can the old binary read the new schema?
- Can old consumers read already-published new messages?
- Are configs/secrets/API contracts compatible?
- Has the data migration written records in a new format?
- Are there committed side effects requiring compensation?
- Can open traffic/sessions move back to the old version?

### 9.4. Choose the action

- If regression is tied to the candidate and rollback is safe: roll back per runbook.
- If regression is tied to an independent feature and its flag can be turned off safely: mitigate first, then decide on rollback.
- If binary rollback is incompatible: keep traffic safe, roll forward a compatible fix, or run a compensating migration.
- If data is already corrupted: contain, stop related writes, scope the impact, and follow the data repair/restore plan.
- If caused by an external dependency: hold/pause rollout, protect the dependency, and avoid blind rollback.

### 9.5. Verify after action

A successful rollback command does not mean the system has recovered. Verify:

- Actual traffic routes to the intended version.
- Error rate, latency, and business success return to acceptable levels.
- No requests/connections reach the candidate beyond the rollback window.
- Queue lag, retries, DLQs, and in-flight jobs stabilize.
- Schema/data invariants and pending transactions are reconciled.
- No duplicate side effects arise from retries or replays.

## 10. When to roll back vs. when to roll forward?

### 10.1. Rollback is usually suitable when

- The bug was introduced by new code/config.
- The previous version is known good.
- Schema, data, messages, and configs remain backward compatible.
- Traffic can shift back without dangerous side effects.
- Rollback duration meets recovery targets.

### 10.2. Roll-forward is usually suitable when

- A migration removed/changed semantics so old code cannot run.
- New data has been written in a format the old version cannot understand.
- The bug is in a migration or state machine and down migration cannot reverse safely.
- A security fix must stay because rolling back would reopen the vulnerability.
- The old version has another serious bug or is incompatible with current dependencies.

### 10.3. Traffic rollback can differ from schema rollback

Blue-Green can switch traffic back to Blue in seconds, yet the shared database still retains the new schema. This can be a successful traffic rollback without a schema rollback. Always record artifact, routing, schema, and data migration states separately.

### 10.4. Restore is a separate decision

Restoring a database can lose writes after the backup timestamp or require log replay. Choose it only after evaluating RPO/RTO, data scope, and cross-system consistency. Never restore an entire database over a buggy code release if the data itself is still valid.

## 11. Decision authority by deployment strategy

| Strategy | Stop authority | Common action | Decision owner |
|---|---|---|---|
| Recreate | On-call can stop/hold maintenance per runbook | Do not start new version or restore old artifact; check downtime and schema | Service owner/IC; DB owner if migration involved |
| Rolling Update | On-call/release owner pauses rollout | Stop rollout, keep old replicas, roll back Deployment revision if compatible | Service owner or IC during incident |
| Blue-Green | On-call can keep traffic on current color | Switch route back to Blue or hold Green at zero traffic | Release owner/service owner; IC if incident |
| Canary | Automation/on-call pauses promotion immediately | Hold/reduce traffic, abort candidate, route to stable | Automated policy within bounds; service owner/IC for expansion decisions |

### 11.1. Recreate

Because the old version may have stopped before the new version became Ready, rolling back may require restarting the old artifact and incurring downtime. The release owner must confirm:

- Old artifact is still accessible and configs/secrets remain valid.
- How far schema migrations have progressed.
- Whether restore or roll-forward is needed instead of restarting the old app.
- Whether the business owner accepts extended downtime if the old startup fails.

### 11.2. Rolling Update

The controller can automatically halt a rollout when `progressDeadlineSeconds` is exceeded, but Deployment status alone neither identifies root cause nor guarantees a valid rollback. On-call/release owners must check ReplicaSets, readiness, events, and metrics before selecting a revision.

Do not scale down all new Pods if they are processing state that cannot be handed off. Check graceful shutdown, sessions, queue consumers, and in-flight requests.

### 11.3. Blue-Green

Traffic switches can usually be reversed quickly, but only safely if Blue is still running and schema/data remain compatible. Keep Blue for the policy-defined rollback window; do not delete Blue right after cutover. The IC decides whether to retain temporary state for investigation.

### 11.4. Canary

Canary lends itself to automated gate-based pause/abort because initial blast radius is small. However, messages, events, or records already emitted/written by the candidate can persist after traffic returns to stable. The release owner must verify compatibility and handle side effects before considering rollback complete.

## 12. Escalation and break-glass

### 12.1. When an authorized person does not respond

Runbooks must define time- and severity-based escalation paths:

- SEV-0/1: page IC/on-call lead immediately; if no response within the defined timeout, escalate to backup engineering manager/incident commander.
- SEV-2: release owner/service owner; if unresponsive, on-call lead has authority to keep the rollout paused.
- Schema/data actions: page database owner or backup on-call; do not run destructive migrations unilaterally.
- Security: page security incident lead; emergency containment per policy may execute before full formal approval.

Escalation timeouts must be defined by the organization based on on-call schedules and severity. Never apply one uniform wait interval to every incident.

### 12.2. Break-glass

Break-glass allows an authorized individual to perform emergency actions when standard processes cannot meet response-time requirements. Requirements:

- Personal identity, temporary privileges, and bounded scope.
- Reason, incident ID, and action recorded before or immediately after execution.
- Audit logs immutable by the operator.
- Notification to owners and approvers after the action.
- Revocation of temporary access and post-incident review.

Break-glass is neither a shared account nor an audit bypass. Never embed emergency credentials in manifests, scripts, or chat logs.

### 12.3. Authority to stop and authority to restore are not necessarily identical

Many people should have authority to pause/stop to limit risk. Authority to restore data, run destructive migrations, or accept data loss must be tighter and require appropriate domain expertise/delegation.

## 13. Decision records and required evidence

Every pause, abort, rollback, roll-forward, or restore needs a decision record.

Minimum fields:

- Incident ID, release/campaign ID, and service.
- Artifact digest/version, config version, and rollout strategy/step.
- Timestamp, region/tenant, and traffic split.
- Trigger metric, query version, window, sample count, and threshold.
- Baseline/stable comparison and confidence if applicable.
- Business/security/data evidence and impact scope.
- Detector, decision-maker, executor, and notified stakeholders.
- Rationale for chosen action; rationale for ruling out alternatives.
- Compatibility checks for schema, messages, data, and config.
- Command/action ID, result, errors, and completion time.
- Post-action verification and incident closure criteria.

Never record tokens, secrets, personal data, or sensitive payloads in decision records. Use IDs referencing access-controlled logs/traces.

### 13.1. Example decision record

```yaml
decision:
  incidentId: INC-2026-042
  releaseId: checkout-2026.11.30-3
  service: checkout-api
  candidate: sha256:REPLACE_WITH_CANDIDATE_DIGEST
  stable: sha256:REPLACE_WITH_STABLE_DIGEST
  scope:
    region: ap-southeast-1
    trafficPercent: 10
  trigger:
    metric: payment_success_ratio
    candidateValue: 0.982
    stableValue: 0.997
    minimumSamplesMet: true
    window: 10m
  severity: SEV-1
  action: PAUSE_THEN_ROLLBACK_TRAFFIC
  decidedBy: incident-commander-on-duty
  consulted:
    - checkout-service-owner
    - payment-data-owner
  compatibility:
    applicationRollback: verified
    schemaRollback: not-required
    messageCompatibility: verified
  result:
    trafficStablePercent: 100
    candidatePercent: 0
    businessMetricRecovered: true
```

This is an illustrative structure. Never use dummy values in production; record actual IDs and results from release/incident systems.

## 14. Rollback/roll-forward decision runbook

1. **Detect:** alert or on-call detects an anomalous signal; create incident/release record.
2. **Validate:** verify metric freshness, samples, cohorts, versions, and impact scope.
3. **Contain:** pause rollout, reduce candidate traffic, or turn off a reversible feature.
4. **Classify:** identify availability, latency, business integrity, security, or data migration.
5. **Escalate:** engage service owner/IC and data/security/business owners based on risk type.
6. **Check rollback compatibility:** binary, schema, messages, data, config, sessions, and side effects.
7. **Select action:** traffic/artifact rollback, roll-forward fix, mitigation, or restore per policy.
8. **Execute:** one designated person/automation executes; avoid multiple controllers issuing conflicting actions simultaneously.
9. **Verify:** health, SLOs, business invariants, queues, data consistency, and actual traffic.
10. **Notify:** document decision, impact, and status to relevant owners.
11. **Close or continue:** close only with stability evidence; file follow-ups for root cause and prevention.

## 15. Example scenarios and decision owners

### 15.1. Canary raises p99 without breaching SLO

Candidate p99 rises 25% above stable, error rate has not breached the hard limit, and sample size is sufficient. Release owner/on-call pauses promotion; service owner inspects traces and DB queries. If regression is confirmed, service owner decides rollback per policy; if caused only by a different traffic mix, adjust cohorts and keep observing.

### 15.2. Corrupted payment transaction detected

A transaction shows signs of incorrect state recording. On-call stops the related candidate/feature and pages the IC; payment/data owner checks ledger and provider state. Security lead joins if unauthorized access is suspected. Do not wait for overall error rate. If binary rollback does not impact the ledger, the app can roll back; if bad data is already committed, reconciliation/compensating transactions or restore is executed per the data owner's decision.

### 15.3. Schema changed, old version incompatible

A migration dropped an old column and the candidate is writing to a new column. Rolling traffic back to the old binary will cause request errors. On-call pauses traffic ramps and keeps the system in its most stable state; service owner and DB owner select a roll-forward bridge or compensating migration. Never run a data-destructive down migration just to restore an old binary.

### 15.4. Shared dependency outage

Both stable and candidate time out against the database. On-call holds/pauses the rollout while the IC coordinates dependency recovery; candidate rollback is performed only if evidence shows the release worsens the situation. Use backpressure, circuit breakers, and load shedding to protect the database during recovery.

### 15.5. Security incident

Candidate is found logging sensitive tokens. On-call/security lead halts the rollout and isolates the affected log path/feature; security lead directs containment, credential rotation, and evidence preservation. Code rollback may be necessary, but does not replace revoking exposed tokens and auditing historical access.

## 16. Lab exercise: building a decision matrix and rehearsing rollback

Run in staging with a simulated release. Never perform restores or destructive migrations in production.

1. **Choose a service.** Describe SLOs, dependencies, schema/data, and rollout strategy.
2. **List triggers.** Include at least one availability, latency, business integrity, security, and telemetry failure trigger.
3. **Set thresholds.** Specify absolute thresholds, baseline-relative thresholds, windows, minimum samples, and severity.
4. **Assign owners.** Map Responsible/Accountable/Consulted/Informed for pause, binary rollback, schema rollback, roll-forward, and restore.
5. **Design automation.** Specify permitted auto pause/abort/rollback actions and mandatory compatibility checks.
6. **Simulate Canary regression.** Candidate increases errors/latency; verify gates pause and on-call receives alerts.
7. **Simulate integrity failure.** Emit simulated events; verify containment does not wait for a long metric window.
8. **Simulate incompatible migration.** Demonstrate binary rollback is blocked and the runbook switches to roll-forward.
9. **Simulate dependency outage.** Stable/candidate both fail; verify the team avoids blind rollback.
10. **Simulate absent decision-maker.** Execute escalation/break-glass per policy.
11. **Execute action in staging.** Roll back traffic/artifact or roll forward a fix; record action IDs and timestamps.
12. **Verify and report.** Check SLOs, business invariants, queue/data consistency, and decision record.

Result table:

| Scenario | Trigger | Initial action | Person A | Person R | Next condition |
|---|---|---|---|---|---|
| Candidate error rate spikes | … | … | … | … | … |
| p99 breaches threshold | … | … | … | … | … |
| Data integrity violation | … | … | … | … | … |
| Security event | … | … | … | … | … |
| Dependency outage | … | … | … | … | … |
| Missing telemetry | … | … | … | … | … |
| Incompatible schema | … | … | … | … | … |

**Completion criteria:** learners build a trigger matrix and authority matrix; demonstrate on-call can pause/contain per policy; identify proper approvers for data/security actions; choose rollback or roll-forward based on compatibility and evidence; and save an auditable decision record.

## 17. Pre-release checklist

- [ ] Every release has a named owner and accountable on-call responder.
- [ ] Rollback/pause triggers specify metrics, thresholds, windows, samples, and scope.
- [ ] Hard triggers exist for data integrity and security, independent of overall error rate.
- [ ] A baseline/control exists to separate regressions from shared incidents.
- [ ] An Inconclusive state exists when telemetry is missing or samples are insufficient.
- [ ] On-call has authority to pause/stop rollouts per runbook.
- [ ] Auto-rollback is enabled only when compatibility and actions are verified.
- [ ] Service owner, IC, DB/data owner, security lead, and business owner have clear duties.
- [ ] Escalation paths and backup responders exist when approvers do not respond.
- [ ] Break-glass uses individual identity, bounded scope, audit, and privilege revocation.
- [ ] Rollback plan covers binary, schema, data, messages, config, sessions, and side effects.
- [ ] Roll-forward/compensation/restore plans have separate conditions and owners.
- [ ] Stable capacity is sufficient to absorb traffic upon rollback.
- [ ] Decision records and release markers are in place.
- [ ] Pause, abort, rollback, roll-forward, restore, and resume have been rehearsed in staging.
- [ ] Post-action verification covers health, SLOs, business invariants, and data consistency.

**Operational principle:** Whoever detects an incident needs the authority to halt rollout expansion; authority to execute rollback must rest on verified compatibility; and data operations, security actions, and business trade-offs must have authorized owners. Define triggers, authority, and escalation before releasing so the team can act fast and justify its decisions during an incident.
