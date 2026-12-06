# Rehearsing Rollbacks and Measuring Actual Recovery Time

## 1. Why rehearse rollbacks?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; and practice traffic shifting, health checking, release observation, data compatibility, and rolling back on Kubernetes or cloud. A deployment strategy is reliable only if the team can recover safely when a release introduces failures.

Having a rollback runbook does not mean the system is ready to roll back. During a real incident, teams may detect failures slowly, not know which revision is stable, lack permissions, find traffic does not shift as expected, discover old Pods lack capacity, or learn the database holds records the old version cannot read. A rollback operation can finish in Kubernetes while users still encounter errors because caches, queues, sessions, DNS, or dependencies have not recovered.

Rollback rehearsals test the entire workflow before a real outage hits. Teams practice recognizing signals, deciding to halt rollouts, restoring versions or shifting traffic, verifying data, and timing each step. The results reveal actual recovery times, bottlenecks, and gaps against RTO/RPO targets.

After this lesson, you will be able to:

- Distinguish rollback, roll-forward, restore, and disaster recovery.
- Understand RTO, RPO, and how to measure actual recovery times.
- Design a rollback rehearsal with clear scope, hypotheses, and success criteria.
- Measure detection, decision, execution, service recovery, and data verification durations.
- Practice rollbacks for Kubernetes, Canary, Blue-Green, databases, and workers.
- Determine when to roll back vs. when to roll forward or restore data.
- Document evidence, variances, and post-rehearsal improvement actions.

## 2. Distinguishing rollback, roll-forward, and restore

These recovery paths address different situations.

| Approach | Meaning | When suitable | Risks to consider |
|---|---|---|---|
| Rollback | Revert application, config, or traffic to a prior state | New release fails and old state stays compatible | New schema/data may be incompatible with old code |
| Roll-forward | Fix the bug with a newer version or forward change | Cannot safely revert to old version or hotfix is faster | Requires testing and controlling subsequent changes |
| Restore | Restore data/system from backup or recovery point | Data is corrupted, lost, or needs saved state restored | May lose data created after recovery point; long recovery time |
| Disaster recovery | Restore service on backup site/region/system | Primary infrastructure or operating region lost | Depends on replication, DNS, identity, network, failover procedures |

Application rollback does not automatically roll back databases, queues, object storage, or external side effects. Database restore is also not the default answer for every faulty release: reverting to an old snapshot can erase valid transactions written afterward.

Before rehearsing, specify exactly what is being rolled back: image, Deployment revision, route, feature flag, config, schema, data, or an entire region. Avoid vague uses of "rollback" that fail to specify which state moves where.

## 3. RTO, RPO, and actual recovery time

### 3.1. RTO — Recovery Time Objective

RTO is the maximum target duration to restore a service to an agreed operational level after an incident. RTO must be tied to a concrete definition of "service recovered": endpoints responding, critical journeys working, or all workloads stabilized.

For example, a 30-minute RTO might mean users can complete checkout within minimum SLO within 30 minutes of incident onset. It does not necessarily mean every batch job, dashboard, or post-incident reconciliation task has finished.

### 3.2. RPO — Recovery Point Objective

RPO is the maximum tolerable data loss, commonly expressed as a time window of data. A 5-minute RPO means the recovery point may lack at most roughly 5 minutes of data under the agreed definition and protection mechanism.

RPO is not rollback duration. A system can restore its application in 2 minutes yet lose 20 minutes of data if only an older recovery point exists. Conversely, near-real-time replication can keep RPO very low while still taking longer to switch traffic and verify service health.

### 3.3. Actual recovery time

Actual recovery time must be measured from timestamps of defined milestones. A useful breakdown:

- `T0` — incident or fault is intentionally injected.
- `T_detect` — system or on-call detects the failure.
- `T_ack` — accountable responder acknowledges and begins handling.
- `T_decide` — decision is made to roll back, roll forward, or take another action.
- `T_action` — recovery action begins.
- `T_service` — critical service/journey works again at the defined level.
- `T_data` — data and side effects are verified safe.
- `T_stable` — service stays stable through the observation window.

Intervals that can be computed:

| Metric | Formula | Meaning |
|---|---|---|
| MTTD | T_detect − T0 | Time to detect |
| Acknowledgement time | T_ack − T_detect | Time for someone to pick up the incident |
| Decision time | T_decide − T_ack | Time to select recovery path |
| Execution time | T_service − T_action | Time from executing action until service returns |
| Service recovery time | T_service − T0 | Elapsed time from incident onset to service restoration |
| Data recovery time | T_data − T0 | Elapsed time until data is verified |
| Stable recovery time | T_stable − T0 | Elapsed time until service stays stable across observation window |

Do not measure only the `kubectl` command or traffic-switch duration. Users are truly served only once critical journeys function and required data checks pass.

### 3.4. Defining completion milestones prior to the drill

A drill may track multiple completion milestones:

- **Service restored:** critical requests succeed and latency/errors sit within thresholds.
- **Data safe:** data, events, and side effects reconciled; no loss or duplicate transactions beyond tolerances.
- **Stable:** metrics remain within thresholds over an observation window.
- **Fully recovered:** service, data, workers, queues, and operational tasks all run normally.

RTO must state which milestone applies. If using Service restored, report Data recovery time and Stable recovery time separately so remaining work is never hidden.

## 4. Designing verifiable recovery objectives

Objectives must be specific, measurable, and tied to business outcomes.

Example:

| Component | Illustrative target | How verified |
|---|---|---|
| Checkout API | Service restored within 15 minutes | Synthetic checkout succeeds; 5xx and p95 within limits |
| Order database | RPO no more than 1 minute | Compare commit positions, transaction logs, and confirmed orders |
| Order worker | Clear backlog within 20 minutes after API recovers | Oldest message age and consumer lag return below limit |
| Payment | Zero duplicate charges or lost transaction states | Reconcile provider references against payment ledger |
| Full journey | Stable for 10 consecutive minutes | Synthetic journeys and business invariants pass |

These are examples only. Real targets must come from SLOs, business needs, infrastructure capabilities, and data-loss tolerances. Never set RTO lower than technically tested capability.

### 4.1. Defining minimum viable service scope

For each service, document:

- Which critical user journeys must work first.
- Which endpoints or operations can temporarily degrade.
- Which dependencies are mandatory vs. which have fallbacks.
- Which background tasks can catch up after the API recovers.
- How much missing or delayed data is acceptable.
- Who signs off on service restored and who signs off on data safe.

A 200 API health check is insufficient if users cannot place orders or check payment status.

## 5. Choosing a rehearsal scenario

Do not start by breaking the entire system. Pick a scenario with a clear hypothesis, controlled scope, and explicit stop conditions.

| Scenario | Simulated failure | Rehearsal objective |
|---|---|---|
| Faulty release | v2 raises 5xx or latency | Detect, hold Canary, and roll back traffic |
| Pod not Ready | Startup/config error post-deploy | Recognize stalled rollout and restore replicas |
| Misconfiguration | Bad new secret/flag/config | Identify config revision and revert to good value |
| Failed Blue-Green cutover | Green errors after receiving traffic | Switch route back to Blue and drain connections |
| Poorly compatible migration | N cannot read new schema/data | Decide app rollback vs. schema/code roll-forward |
| Failing consumer | Worker N+1 fails on new messages | Preserve messages, roll back, or use compatibility consumer |
| Degraded dependency | Cache/DB/payment provider timeouts | Scope blast radius and engage fallback |
| Region outage | One region unavailable | Fail over traffic and measure per-region recovery |

Match scenarios to team readiness. Begin in staging or a production-like rehearsal environment; run production game days only with explicit scope, operational sign-off, guardrails, and clear stop mechanisms.

## 6. Preparing a rollback rehearsal

### 6.1. Writing a hypothesis

A good hypothesis is falsifiable. Example:

"When checkout v2 exceeds the 5xx threshold for 3 minutes at 10% Canary, on-call detects it within 2 minutes, pauses traffic within 1 minute, shifts traffic back to v1 within 4 minutes, after which synthetic checkout recovers with zero duplicate orders."

The hypothesis should state initial conditions, trigger event, expected actions, time milestones, and verification outcomes.

### 6.2. Assigning participants and roles

| Role | Responsibility |
|---|---|
| Exercise lead | Coordinates, guards scope, decides whether to halt the drill |
| Incident commander | Receives signals, delegates tasks, logs decisions |
| Release operator | Executes pause/rollback/traffic switch |
| Service owner | Confirms behavior and critical journeys |
| Data owner/DBA | Verifies schemas, transactions, backups, and data integrity |
| Observer/timekeeper | Records timestamps, actions, blockers, and evidence |
| Communications owner | Broadcasts status updates to stakeholders via agreed channels |

One person may wear multiple hats in small teams, yet the operator executing actions should never be the sole timekeeper and self-approver of success.

### 6.3. Defining stop conditions

Halt the drill immediately if:

- Real traffic or data is impacted beyond approved scope.
- Data loss or irreversible side effects become a risk.
- Shared dependencies breach guardrails.
- No verified recovery path remains.
- Exercise lead or service owner calls a stop.
- Scenario diverges from expected conditions and introduces unintended risk.

Stop conditions must be agreed upon before starting, never improvised once issues spread.

### 6.4. Pre-injection preparation

- Record release ID, image digest, Deployment revision, and config version.
- Confirm the previous stable version still exists and can start.
- Verify capacity to absorb returning traffic.
- Check database schema and backward compatibility.
- Check queues, in-flight messages, consumer offsets/acks, and DLQs.
- Verify backups/recovery points if the scenario involves data.
- Open dashboards, logs, traces, event timelines, and synthetic monitors.
- Verify access permissions and runbooks.
- Notify teams sharing dependencies or resources.
- Synchronize clocks and agree on timezone.

Never start without knowing the exact stable version or verifying the recovery path.

## 7. Steps to run a rehearsal

A standard drill round follows this sequence:

1. **Baseline:** confirm the service is healthy and traffic/data are normal.
2. **Inject:** trigger the fault within the chosen scope.
3. **Detect:** watch alerts/synthetic monitors and log detection time.
4. **Triage:** identify affected version, route, region, cohort, and dependencies.
5. **Decide:** choose rollback, roll-forward, traffic shift, or pause.
6. **Execute:** carry out actions per runbook.
7. **Verify service:** check critical journeys, error rates, latency, and capacity.
8. **Verify data:** reconcile records, events, payments, and side effects.
9. **Observe stability:** hold an observation window long enough to catch delayed failures.
10. **Close:** document results, timings, variances, and action items.

Never skip "Verify data" merely because HTTP responses succeed. The HTTP layer can recover while corrupted records or stuck messages remain.

## 8. Timing recovery with an evidence-backed timeline

### 8.1. Recording event timestamps

Observers should pull automated timestamps from alerts, deployment events, audit logs, brokers, and synthetic monitors. For manual timestamps, standardize clocks and timezones.

| Milestone | Timestamp | Evidence |
|---|---|---|
| T0 — fault injected | 10:00:00 | Exercise event / change log |
| T_detect — alert fires | 10:01:20 | Alert event |
| T_ack — on-call acknowledges | 10:02:10 | Incident timeline |
| T_decide — rollback chosen | 10:03:40 | Decision log |
| T_action — rollback starts | 10:04:00 | Deployment audit |
| T_service — synthetic passes | 10:08:30 | Synthetic result |
| T_data — reconciliation passes | 10:12:00 | Reconciliation report |
| T_stable — stable over window | 10:18:30 | Dashboard snapshot |

In this example:
- MTTD = 1 minute 20 seconds.
- Acknowledgement time = 50 seconds.
- Decision time = 1 minute 30 seconds.
- Service recovery time = 8 minutes 30 seconds.
- Data recovery time = 12 minutes.
- Stable recovery time = 18 minutes 30 seconds.

Milestones are illustrative. Calculate metrics only when timestamps have clear sources and definitions.

### 8.2. Do not measure only from when the operator starts typing

Measuring only rollback command execution omits detection, triage, approval waiting, and verification. For RTO, measure from agreed incident onset to the defined `service restored` or `fully recovered` milestone.

### 8.3. Record waiting times too

Recovery duration often consists mostly of waiting:
- Waiting for alerts to route to the right responder.
- Waiting to identify the release or dependency.
- Waiting for approvals or access permissions.
- Waiting for Pod startup/readiness.
- Waiting for DNS/cache/session expiration.
- Waiting for queues to catch up.
- Waiting for reconciliation or data validation.

Separate active work time from wait time to see whether tooling, processes, or system capacity needs optimization.

## 9. Rehearsing rollback on Kubernetes

Suppose Deployment `checkout-api` runs v42 and must revert to stable revision v41.

### 9.1. Confirm cluster and current state

~~~bash
kubectl config current-context
kubectl -n checkout get deployment checkout-api -o wide
kubectl -n checkout get replicasets -l app=checkout-api
kubectl -n checkout get pods -l app=checkout-api -L version -o wide
kubectl -n checkout rollout history deployment/checkout-api
~~~

Verify exact cluster, namespace, Deployment, and revision before mutating anything. Never run rollback against a similar-looking service name or unverified context.

### 9.2. Execute rollback

~~~bash
kubectl -n checkout rollout undo deployment/checkout-api
kubectl -n checkout rollout status deployment/checkout-api --timeout=180s
kubectl -n checkout get pods -l app=checkout-api -L version -o wide
~~~

`undo` restores the Pod template from Kubernetes's prior revision. In production, verify target revision and image digest first; pass an explicit revision number after checking history. Never assume the immediately preceding revision is always the intended stable version.

### 9.3. Post-rollback verification

- Deployment and ReplicaSet reach desired state.
- Pods are Ready without abnormal restart spikes.
- Actual traffic returned to v41.
- Synthetic login/checkout or critical journeys pass.
- 5xx, timeouts, and p95/p99 return within limits.
- DB connections, caches, queues, and downstreams are not overloaded.
- No new records exist that v41 cannot read.
- No requests or jobs were processed in duplicate.

### 9.4. Limitations of `rollout undo`

`kubectl rollout undo` changes only the Pod template. It does not:
- Roll back database migrations.
- Restore acked/committed messages or recall published events.
- Undo payments, emails, webhooks, or external side effects.
- Clear caches or sessions written in a new format.
- Switch DNS/Gateways/feature flags outside the Deployment.

Runbooks must include separate steps for all of those states.

## 10. Rehearsing Blue-Green and Canary

### 10.1. Blue-Green

In Blue-Green, two environments run in parallel. When Green fails post-cutover:

1. Confirm whether the fault belongs to Green or a shared dependency.
2. Check Blue is still running and has sufficient capacity.
3. Switch routes/service selectors back to Blue via the defined mechanism.
4. Confirm live traffic actually returned to Blue.
5. Drain Green connections/sessions per plan.
6. Run synthetic journeys and check business outcomes.
7. Verify Blue can read data written by Green.
8. Keep Green isolated for investigation rather than deleting right away.

If Green wrote schemas or values Blue cannot parse, switching traffic back to Blue can trigger post-cutover data errors. Test compatibility before the drill.

### 10.2. Canary

In Canary, rollback may mean setting v2 weight to 0%, turning off cohorts/feature flags, or routing 100% traffic to v1.

1. Pause traffic ramp steps.
2. Identify affected cohorts/versions.
3. Set v2 weight to 0 or turn off flags per runbook.
4. Confirm new requests no longer hit v2.
5. Drain in-flight requests and workers if present.
6. Verify v1 has capacity and data compatibility.
7. Run synthetic checks against v1.
8. Monitor shared dependencies and data written by v2.

Traffic rollback does not automatically stop workers or undo side effects. Check every workload tied to the release.

### 10.3. Measuring stage durations

In multi-stage Canary, log durations for pause, weight reduction, draining, and achieving synthetic pass. In Blue-Green, measure route switch and session draining separately. This reveals what truly dominates RTO.

## 11. Rehearsing database and data rollback

Databases require maximum care because many migrations cannot be safely reversed.

### 11.1. Classifying changes

| Change | Rollback feasibility | Approach |
|---|---|---|
| Additive column/table | Usually safe to retain when rolling back app | Keep expanded schema; revert app to compatible version |
| Data backfill | Depends on mappings and concurrent writes | Reconcile, forward-fix, or recover from copies |
| Rename/drop column | Can break old binaries | Expand-Migrate-Contract; avoid drops during rollback window |
| Semantics/enum change | Hard to invert once new values are written | Keep compatibility readers or roll forward |
| Lossy data transformation | Cannot invert from transformed data alone | Backups, mapping logs, and recovery plans |
| Destructive DDL | May require restore/forward-fix | Rehearse on production-equivalent copies |

### 11.2. Rolling back application while keeping expanded schema

This is usually safer when N+1 only added columns/tables and N still runs against the new schema. Revert the app to N while retaining the new DB structure. After investigation, teams can roll forward code or complete the migration.

There is no need to drop new columns just to "make the database look like before." Column-dropping DDL can cause locks, data loss, or additional risk.

### 11.3. When is data restore needed?

Restore fits when data is corrupted or lost and cannot be fixed safely via forward-fix/reconciliation. Before restoring:
- Determine the recovery point and data written afterward.
- Calculate actual RPO.
- Identify transactions needing replay from logs/queues/providers.
- Assess impact on other services sharing the database.
- Test restore in an isolated environment and measure duration.
- Obtain owner approval for any data loss or reconstruction.

Never restore an old snapshot mechanically if it will wipe valid transactions after the snapshot.

## 12. Rehearsing queues, workers, and background tasks

Consumer rollback must preserve already-published messages.

Check:
- Can consumer N read messages created by producer N+1?
- Which messages are in-flight or unacked/uncommitted?
- Are offsets preserved cleanly when swapping binaries?
- Do retries/DLQs contain new schemas?
- Are consumers idempotent upon redelivery?
- Does queue backlog grow past SLA?
- Do downstream emitted events have side effects needing reconciliation?

During drills, stop polling/fetching, drain handlers, ack/commit completed messages, and let the broker redeliver unfinished ones. Never purge queues or reset offsets merely to make dashboard lag hit zero.

Post-rollback, restart consumers at low concurrency, verify schemas and business invariants, then ramp speed gradually. Measure API service recovery time separately from queue catch-up time.

## 13. Checking dependencies, caches, sessions, and routing

An application rollback may still leave user experience broken if auxiliary state stays on the new version.

| Component | Post-rollback issue | Verification/recovery approach |
|---|---|---|
| Cache | v2 wrote serializers/keys v1 cannot parse | Key versioning, multi-format readers, controlled invalidation |
| Session/token | New claims or signing keys incompatible | Verify validators, key rotation, session lifetimes |
| DNS/Gateway | Traffic still routes to new endpoint | Check routes, weights, TTLs, actual request versions |
| Connection pool | Old connections hold stale sessions or endpoints | Drain, reconnect, monitor pool saturation |
| Feature flag | Flag stays enabled for failing cohort | Confirm evaluation and propagation across all replicas |
| Identity provider | New config/redirect/certificate active | Check login journeys and trust configurations |
| External provider | Payment/webhook already executed side effects | Query references and reconcile; do not retry with new keys |
| Object storage/CDN | New files or cached assets published | Check versioning, cache invalidation, backward compatibility |

Never flush caches globally by reflex. Blanket cache invalidation can trigger stampedes and overload databases. Pick appropriate scope and pacing.

## 14. Verifying recovery across multiple layers of evidence

A rehearsal passes only when evidence covers all required layers.

### 14.1. Workloads

- Deployments/ReplicaSets/Pods in desired state.
- Exact image digest/version running.
- Pods Ready; restarts and terminations stable.
- Capacity sufficient for current traffic.

### 14.2. Traffic and user experience

- Live routing hits the right version.
- Synthetic critical journeys succeed.
- Error rates, timeouts, and latency within bounds.
- No important cohorts/regions masked by global averages.

### 14.3. Data and business logic

- Record counts, invariants, and transaction states valid.
- Zero duplicate payments/orders outside rules.
- Events/queues processed accurately without dropped messages.
- CDC/replication caught up if relevant.
- External side effects reconciled.

### 14.4. Stability

- Metrics hold within limits across the observation window.
- Queue backlogs shrink back to normal.
- Dependencies show no rising saturation.
- No delayed failures emerge from jobs or old clients.
- Accountable owners sign off on status.

## 15. Calculating recovery times and comparing against targets

Example: a service sets RTO at 15 minutes and RPO at 1 minute. During the drill:

| Metric | Measured | Target | Assessment |
|---|---|---|---|
| MTTD | 1 min 20 sec | ≤ 2 min | Pass |
| Acknowledgement | 50 sec | ≤ 1 min | Pass |
| Decision time | 1 min 30 sec | ≤ 2 min | Pass |
| Service recovery | 8 min 30 sec | ≤ 15 min | Pass |
| Data recovery | 12 min | ≤ 15 min | Pass |
| Stable recovery | 18 min 30 sec | ≤ 15 min if RTO includes stability | Fail |
| Data loss window | 20 sec | ≤ 1 min | Pass |

Results show endpoints recovered within the 15-minute RTO, yet full stability took 18 minutes 30 seconds. If organizational RTO is defined as Fully recovered, the drill failed. Adjust either definitions or workflows—never relabel results just to polish a report.

RPO is assessed separately via lost data or transaction gaps, never inferred from service recovery time.

### 15.1. Analyzing the largest time contributors

Break total duration into:
- Alert detection and routing.
- Acknowledgement/triage.
- Decision making.
- Rollback execution.
- Startup/readiness/traffic draining.
- Data reconciliation.
- Stable observation.

Focus improvements on the longest or highest-variance segments. For instance, if rollback commands take 2 minutes while waiting for approval takes 8 minutes, optimizing CLI flags will not fix the main bottleneck.

## 16. Documenting results and improving runbooks

After the drill, produce an auditable record.

| Field | Contents |
|---|---|
| Exercise ID | Drill identifier |
| Service/release | Service, release ID, image digest |
| Strategy/stage | Canary 10%, Blue-Green, Rolling Update... |
| Scenario | Simulated failure |
| Start/end | T0, T_service, T_data, T_stable |
| RTO/RPO | Applicable targets |
| Actual recovery | Service/data/stable recovery times |
| Data validation | Reconciliation outcomes and discrepancies |
| Evidence | Alerts, deployment audits, logs, traces, dashboards |
| Outcome | Pass/Fail/Partial |
| Blockers | Permissions, tooling, missing info, dependencies |
| Action items | Tasks, owners, due dates, verification criteria |

### 16.1. Action items must be measurable

Avoid vague items like "improve rollback." Write concrete actions, such as:

- Add release ID and image digest labels to dashboards by date X.
- Automate stable revision lookup in the pipeline.
- Add per-version and per-region synthetic checkout checks.
- Add tests verifying N can read post-migration schemas.
- Add inbox/idempotency to consumers before allowing retries.
- Re-rehearse and prove service recovery under 10 minutes.

Each action item needs an owner, due date, and verification evidence.

## 17. Common mistakes during rollback rehearsals

**Only running `undo`.** This proves Kubernetes mechanics, not user recovery. Add synthetic journeys, routing checks, and business validations.

**Skipping baseline capture.** Without a baseline, you cannot confirm normal operation returned. Save baselines and SLOs before injecting faults.

**Failing to measure from T0.** Measuring only execution time makes RTO look artificially short. Track detection, decision, execution, data, and stability times.

**Dropping new schemas alongside app rollback.** Risks data loss or table locks. Keep expanded schemas through the rollback window using Expand-Migrate-Contract.

**Ignoring queues and side effects.** APIs can look green while messages are lost or payments duplicate. Reconcile brokers, workers, and external providers.

**Using real data carelessly in game days.** Risks real transactions or unintended impact. Use test tenants/data, sandboxes, and stop conditions.

**Skipping capacity checks on old versions.** v1 may choke when taking 100% traffic back. Verify autoscaling, connection pools, and dependencies before rolling back.

**Closing the drill the instant alerts turn green.** Delayed errors or backlogs can appear later. Hold the stability window and check background tasks.

**Rehearsing too infrequently.** Runbooks, permissions, and environments drift. Schedule drills by criticality and after major changes.

## 18. Lab exercise: measuring checkout rollback RTO/RPO

A checkout service deploys v42 at 10% Canary. After 3 minutes, synthetic checkout detects 5xx errors and duplicate orders in the test cohort. The setup includes:
- Kubernetes Deployments with v41 and v42.
- Shared database with an already-expanded schema.
- `order-events` queue with v41/v42 consumers.
- Payment provider sandbox supporting idempotency keys.
- Gateway weighted routing.
- Target RTO 15 minutes, target RPO 1 minute.

During the drill, the team records:

| Event | Time |
|---|---|
| Inject v42 fault | 09:00:00 |
| Alert fires | 09:01:10 |
| On-call acknowledges | 09:02:00 |
| Rollback decided | 09:03:30 |
| Canary paused | 09:04:00 |
| Traffic shifted back to v41 | 09:06:00 |
| Synthetic checkout succeeds | 09:07:30 |
| Order/payment reconciliation completes | 09:11:00 |
| Queue catches up and stabilizes | 09:17:00 |

Answer:

1. What are MTTD, acknowledgement time, decision time, and service recovery time?
2. What are data recovery time and stable recovery time?
3. If RTO is defined up to Service restored, did the drill pass?
4. If RTO is defined up to Fully recovered, what is the outcome?
5. What must be verified before shifting 100% traffic back to v41?
6. How should duplicate orders/payments and published messages be handled?
7. Why shouldn't the new schema be dropped immediately after rollback?
8. Propose three action items to shorten recovery time next round.

### Reference guidance

- MTTD = 1 minute 10 seconds.
- Acknowledgement time = 50 seconds.
- Decision time = 1 minute 30 seconds.
- Service recovery time = 7 minutes 30 seconds.
- Data recovery time = 11 minutes.
- Stable recovery time = 17 minutes.

If the 15-minute RTO ends at Service restored, the drill passes. If RTO ends at Fully recovered requiring queue catch-up/stability, it fails at 17 minutes. Document the exact RTO definition in the service agreement.

Before routing 100% traffic back to v41, verify v41 has enough capacity, reads the expanded schema, handles events remaining in the queue, and has compatible cache/session and feature flag states. Reconcile order IDs, payment provider references, inbox/deduplication records, and acked/committed messages. Never issue a new payment with a different idempotency key to "retry" an uncertain transaction.

Keep the expanded schema after rollback. Investigate duplicates and data written by v42; contract only after the rollback window closes and all old readers/writers are resolved. Action items might include automating pause/traffic switching, adding per-version and queue dashboards, and adding order/payment reconciliation/idempotency tests.

## 19. Rollback rehearsal checklist

### Before the drill

- [ ] Hypothesis, scope, RTO/RPO targets, and success criteria defined.
- [ ] T0, Service restored, Data safe, and Stable milestones defined.
- [ ] Owner, exercise lead, operator, and observer/timekeeper assigned.
- [ ] Cluster/context, release ID, image digest, and stable revision verified.
- [ ] Old version capacity and database/event/cache compatibility checked.
- [ ] Dashboards, logs, traces, synthetic monitors, and deployment audits ready.
- [ ] Stop conditions, data boundaries, and fallback recovery plan established.
- [ ] Stakeholder teams notified and operator permissions confirmed.

### During the drill

- [ ] Timestamps recorded from verifiable sources.
- [ ] Detection, acknowledgement, decision, and execution measured separately.
- [ ] Rollout paused and blast radius inspected.
- [ ] Rollback/traffic switch executed per runbook.
- [ ] Pods, routing, synthetic journeys, and SLOs verified.
- [ ] Databases, queues, payments, and side effects reconciled.
- [ ] Backlogs and stability window monitored.
- [ ] Drill halted if guardrails breach or real data is at risk.

### After the drill

- [ ] Service/data/stable recovery times calculated.
- [ ] RTO/RPO evaluated against agreed definitions.
- [ ] Evidence archived with explicit exceptions noted.
- [ ] Bottlenecks and root causes identified.
- [ ] Action items created with owners, due dates, and verification methods.
- [ ] Runbooks/dashboards/tests updated after changes.
- [ ] Follow-up rehearsal scheduled for unmet criteria.

## 20. Operational principles to remember

Rollback rehearsals must test the entire journey from incident onset until both service and data are genuinely safe. Separate RTO from RPO, define Service restored, Data safe, and Stable milestones explicitly, and log evidence-backed timestamps for every step. Command execution time is only a small fraction of total recovery time.

Choose controlled-scope scenarios, verify capacity and compatibility before acting, protect data and messages, and validate critical journeys alongside business invariants. If application rollback is unsafe against new schemas or data, consider keeping expanded schemas, rolling forward, or executing planned data recovery. After each drill, convert bottlenecks into owned action items and re-rehearse to prove recovery times improved.
