# Conditions to Continue, Pause, or Trigger a Recovery Plan

Once a new version begins receiving traffic, the release team must decide whether to continue the rollout, hold the current percentage to observe longer, pause, or trigger a recovery plan. This decision must rely on runtime and business signals, affected user scope, data quality, and the ability to return safely to a healthy state.

A dashboard full of charts cannot deliver consistent decisions on its own. Prior to rollout, teams must define which signals act as release gates, which baseline serves for comparison, which thresholds require stopping, minimum observation duration, and who holds decision authority. With clear criteria upfront, operators can act quickly without reinterpreting standards mid-incident.

## 1. Three Core Decisions in a Rollout

During each rollout phase, operational state generally falls into one of three paths:

- **Continue:** mandatory gates pass, signals remain stable across the observation window, and no stop conditions trigger. Traffic can increase or advance to the next phase.
- **Pause:** data is insufficient, anomalous signals need verification, or a dependent condition is incomplete. Hold the current share and avoid expanding blast radius while investigating.
- **Recover:** severe thresholds have been breached or evidence confirms errors impacting users or data. Execute prepared actions such as shifting traffic back to the prior version, disabling feature flags, rolling forward, compensating, or restoring data.

Pausing is a deliberate decision, not a failure state. It buys time to verify unclear signals without exposing more users. Conversely, when mandatory recovery triggers fire, continuing merely to observe without acting widens incident scope.

## 2. Defining Release Gates Before Starting

A release gate is a condition that must pass before a rollout advances to the next step. Gates should align with the change's risk profile and service objectives.

Common gate categories:

1. **Artifact and configuration:** matching digest, source revision, config revision, signer, and policy.
2. **Runtime health:** ready replicas, completed startup, no abnormal restarts, and reachable dependencies.
3. **Reliability:** error rate, timeouts, availability, and request success rate within bounds.
4. **Performance:** p50/p95/p99 latency, throughput, queue lag, and saturation within allowed degradation limits.
5. **Business correctness:** transactions, payments, orders, jobs, or business outputs violate no invariants.
6. **Data integrity:** zero severe data corruption; migrations and consumers remain compatible.
7. **Security:** no severe security findings or new policy violations detected.
8. **Observability:** metrics, logs, traces, deployment markers, and alerts operate well enough to evaluate the phase.
9. **Recovery readiness:** rollback/roll-forward plans are executable and accountable owners are ready.

Not every service needs identical thresholds for every gate. A read-only API, a payment system, and a batch worker carry different risk profiles. Service owners must bind gates to their service's SLOs, data, and business impact.

## 3. Selecting Signals That Reflect Real User Experience

Never evaluate a rollout purely on CPU, memory, or Pod statuses. Infrastructure indicators can look normal while requests fail due to logic bugs, or spike briefly during warm-up while users remain well served.

Combine signals across layers:

- **Availability:** rate of successful requests or transactions per service definition.
- **Error rate:** categorized 5xx, application errors, timeouts, and business failures.
- **Latency:** p50/p95/p99 percentiles, dependency durations, and end-to-end transaction time.
- **Traffic:** request rate, user/tenant counts, and processed messages or batches.
- **Saturation:** CPU, memory, thread/worker pools, connection pools, file descriptors, and queue capacity.
- **Dependency health:** databases, caches, brokers, identity providers, and partner APIs.
- **Business outcomes:** payment success rate, valid orders, workflow completion rate, or accurately persisted records.
- **Data correctness:** duplicates, missing records, invariant breaches, reconciliation mismatches, and dead-letter queues.

Tracking a compact set of meaningful signals beats watching dozens of charts disconnected from decisions. Each gate signal needs a definition, data source, ingestion lag, owner, and breach action.

## 4. Establishing a Pre-Rollout Baseline

A baseline is the reference state used to assess shifts once the new version receives traffic. Without a sound baseline, teams struggle to separate release impact from inherent system variance.

Baselines should draw from:

- Recent periods of normal service operation.
- Matching hours/days when traffic exhibits seasonality or cycles.
- A control group not receiving the new version during canary.
- Agreed SLOs and error budgets.
- Metric distributions across regions, tenants, endpoints, or transaction types.

Record both averages and distributions. Average latency can hold steady while p99 spikes; global error rate can stay low while a critical endpoint fails heavily. Segment baselines into meaningful groups with adequate sample sizes.

If the service is already experiencing an incident or abnormal load prior to rollout, resolve it or record the degraded condition explicitly. Never use an already degraded baseline to excuse poor quality in the new version.

## 5. Setting Warning, Pause, and Recovery Thresholds

Not every alert warrants a rollback. Tier thresholds to match severity:

| Level | Meaning | Typical action |
|---|---|---|
| Normal | Metrics sit within baseline/SLO bands | Continue scheduled observation |
| Warning | Mild degradation or new signal needing checks | Increase scrutiny, inspect segments and dependencies |
| Pause threshold | Signals breach bounds allowed for rollout expansion | Hold traffic weight, halt next phase, investigate |
| Recovery threshold | Severe errors, data violations, or rapid SLO burn | Trigger approved recovery plan |
| Critical stop | Active safety, security, or data-loss risk | Halt impact immediately, contain, notify incident owner |

Thresholds can rely on absolute values, baseline deltas, percentage increases, or combined conditions. For instance, p95 breaching SLO for 5 minutes alongside error rate jumping over control may trigger a pause, whereas corrupted payment amounts may demand immediate recovery despite low request volume.

Bind thresholds to time windows and minimum sample counts. Single spikes can be noise; rare severe defects cannot wait for statistical sample targets. Clearly distinguish statistical conditions from mandatory safety triggers.

## 6. SLOs and Error Budgets in Rollout Decisions

A Service Level Objective (SLO) defines a reliability target over a window, such as request success rate or latency below a limit. An error budget is the allowable failure margin inside that SLO window.

During rollouts, SLOs anchor evaluation to real user experience rather than deployment status alone. If a new version burns error budget abnormally fast, teams can pause or recover before causing prolonged SLO breaches.

Key principles:

- Align SLIs/SLOs with critical user journeys.
- Monitor error budget burn rate over short and long windows.
- Prevent aggregate metrics from masking failures in key endpoints or cohorts.
- Scale rollout thresholds to release risk and reliability policy.
- When error budgets are exhausted or burning rapidly, restrict high-risk changes per service policy.

SLOs do not replace gates for data integrity, security, or compliance. A system can hit availability targets while writing corrupted data; those checks must be evaluated independently.

## 7. Observation Windows and Warm-Up Periods

After shifting a slice of traffic, wait long enough to gather meaningful signals. Too short a window risks reacting to small samples; too long delays defect detection.

When sizing observation windows, factor in:

- Metric scraping, aggregation, and ingestion latency.
- Request rates and required sample counts for comparison.
- Warm-up for JVMs, caches, connection pools, or JIT compilers.
- Time for autoscalers to add capacity.
- Job, batch, queue, and scheduled-task cycles.
- Latency of external dependencies or callbacks.
- Time needed to observe end-to-end business flows.

Never treat a fixed sleep timer as proof of stability. Use metric-backed conditions with deadlines: advance phases only when sample minimums are met, metrics stay within limits continuously across the window, and mandatory gates pass. If traffic is too sparse to evaluate, add synthetic checks or extend the observation window.

## 8. Segmenting Signals by Version and Blast Radius

Service-wide metrics hide failures isolated to the new version or a user slice. Segment signals along appropriate dimensions:

- Service version or artifact digest.
- Region, cluster, availability zone, and cell.
- Canary cohort, tenant, or user group.
- Endpoint, RPC method, or transaction type.
- Client version or API version.
- Dependency, database shard, or queue partition.

For example, overall error rate may be 0.3% while the 10% canary sees 3%. Aggregate views alone miss a severe bug. Conversely, a shared dependency outage hits both control and canary equally; comparing both prevents blaming the new artifact unfairly.

Avoid putting unique IDs like deployment ID or user ID into metric labels if they cause high cardinality. Keep bounded dimensions on metrics; store granular IDs in logs, traces, or change events.

## 9. Comparing Canary Against Control

When a control group stays on the old version, canary/control comparisons isolate release impact from system-wide shifts.

Evaluation flow:

1. Select canary and control groups with comparable traffic characteristics.
2. Record baselines for both groups before shifting traffic.
3. Route a small traffic share to the new version.
4. Compare error rate, latency, throughput, and business outcomes across identical windows.
5. Verify balanced traffic mix, regions, tenants, and dependencies.
6. Increase traffic only when deltas stay within limits and other gates pass.

If canary receives complex requests while control receives simple ones, raw comparison misleads. Stratify by endpoint, tenant, or transaction type. Canary and control are also non-independent if they write the same database or share a failing dependency; evaluate shared dependencies and shared state explicitly.

## 10. Conditions to Continue Rollout

Advance to the next phase only when all criteria hold:

- Artifact digest and config revision match the approved release.
- Readiness and health checks pass across current targets.
- Error rate, latency, and availability remain within limits.
- No saturation signs or insufficient capacity headroom for the next phase.
- Business metrics and data invariants pass; zero severe duplicate or missing records.
- Dependencies and queues show no abnormal backlog.
- No new security or policy findings exceed limits.
- Observation window collected enough data with no unexplained alerts.
- Recovery plan remains viable for the expanded traffic scope.

Continue decisions should document current phase, next phase, checked metrics, observation duration, and the human or automation identity deciding. Automated rollouts must log policy versions and measured values so operators understand why pipelines advanced.

## 11. Conditions to Pause Rollout

Pausing fits when evidence is insufficient to continue without yet justifying immediate recovery.

Examples:

- Metrics trend downward while sample counts remain too small.
- p95 ticks up slightly without errors, warranting cache/warm-up checks.
- One region lags on readiness while other regions look steady.
- A dependency shows unusual latency with unclear ties to the release.
- Dashboards or telemetry drop out, blocking accurate assessment.
- A migration batch runs slower than planned while data stays consistent.
- Approvals or change-window conditions remain pending.

When pausing:

1. Hold or reduce traffic weight per defined procedure.
2. Do not expand to additional targets, regions, or cohorts.
3. Emit a `rollout.paused` change marker with reason and timestamp.
4. Preserve logs, traces, metrics, and system state.
5. Assign an investigation owner and re-evaluation deadline.
6. Decide to continue, cancel the phase, or recover once evidence arrives.

Pauses must not drag on indefinitely. Enforce timeouts or review deadlines; if observability cannot be restored or gates cannot pass in time, transition to the defined safe state.

## 12. Conditions to Trigger a Recovery Plan

Trigger recovery when thresholds breach or mandatory safety rules fire. Examples:

- Error rate or timeouts breach recovery thresholds across the defined window.
- SLO burn rate climbs rapidly and keeps worsening.
- Critical transactions fail or produce wrong business outputs.
- Data invariants break, records duplicate or drop, or migrations corrupt data.
- The new version causes saturation impacting neighboring services.
- Unexpected security or authorization bugs appear.
- Widespread health-check failures occur without timely recovery.
- Rollout safety state cannot be verified after an impactful operation.

Recovery may mean rolling back traffic or code, disabling feature flags, pausing consumers, rolling forward, compensating, or restoring data. Not every defect calls for an artifact rollback; pick the action that addresses the root failure without losing valid data.

## 13. Choosing the Right Recovery Action

| Scenario | Initial action | What to verify |
|---|---|---|
| Bug isolated to canary and old version is data-compatible | Stop traffic increases, shift traffic back to old version | Schema/data compatibility, old-version capacity |
| New feature fails while base code is stable | Disable feature flag or shrink cohort | Whether flag truly blocks all side-effect paths |
| Migration ran and new data breaks old code | Keep schema, evaluate roll-forward | Whether patched code can read current data |
| External dependency fails across both versions | Pause rollout, handle dependency incident | Evidence that release is not amplifying impact |
| New queue consumer writes bad side effects | Pause consumer/producer per plan, reconcile messages | Processed messages, idempotency, and compensation |
| Misconfiguration in one region | Restore config revision or isolate region | Artifact correctness, completion of config propagation |
| Widespread data loss or corruption | Stop writers, preserve evidence, trigger data recovery plan | RPO/RTO, backups/PITR, preserving valid post-backup data |
| Insufficient telemetry to evaluate | Pause rollout and restore observability | Which signals are missing, which independent sources exist |

Rollback is safe only when the old version remains compatible with current data and dependencies. When incompatible, rolling forward or compensating can carry lower risk.

## 14. Prerequisites Before Rolling Back Traffic or Code

Before shifting traffic back to the old version, verify:

- The old version remains available with sufficient capacity to absorb load.
- The old version can still interpret new schemas and data accurately.
- New writers/workers are stopped or gated so they do not keep writing incompatible data.
- Message backlogs, sessions, caches, and long-lived connections are evaluated.
- No destructive or irreversible migrations sit unhandled.
- Config and secret references for the old version remain valid.
- Routing shifts and connection draining can execute safely.
- A coordination owner, executor, and post-rollback verification criteria are ready.

Never tear down the new environment immediately upon shifting traffic back. Preserve logs, metrics, and artifacts for investigation; isolate failing workloads from traffic as needed.

## 15. Recovering Data and Side Effects

If a release wrote data or called external systems, switching code versions does not undo those effects. Separate code rollback from data recovery.

Before running down-migrations or restoring snapshots, establish:

- Which data was affected and over what time window.
- Whether selective repair works or full restoration is required.
- Whether backups/PITR exist and have been restore-tested.
- How valid transactions committed after the backup will be preserved.
- Which events or messages were published or consumed.
- Whether external side effects like payments, emails, or webhooks need compensation.
- Who approves data changes and who verifies post-recovery integrity.

If new data breaks old code, keep the schema and roll forward a fix. When external side effects occurred, rely on idempotency keys, audit logs, and compensation workflows. Never run destructive migrations solely to turn pipelines green.

## 16. Automating Decisions While Retaining Control

Automation can evaluate metrics and advance phases, provided actions stay bounded by policy. Sound automation must explain which signals triggered each decision, which values were measured, and which actions ran.

A control loop can follow:

1. Collect metrics by service/version/region/cohort.
2. Wait for sufficient window duration and sample counts.
3. Check hard gates such as data integrity and security.
4. Evaluate continue, pause, or recover thresholds.
5. Execute policy-permitted actions.
6. Emit change markers and archive decision records.
7. Verify actual post-action state.

Automation should cap traffic step sizes, enforce pause timeouts, and trip circuit breakers on severe signals. Destructive actions or data recovery should require human approval. Maintain an override to halt automation if telemetry fails or controllers lose connectivity.

## 17. Decision Records for Every Phase

Every significant decision should leave a record clear enough for others to understand why a rollout continued, paused, or recovered.

Records should include:

- Release ID, deployment ID, artifact digest, and config revision.
- Service, environment, region, cohort, and rollout phase.
- Evaluated timeframe and comparison baseline.
- Checked metrics/gates, observed values, and thresholds.
- Outcome: `continue`, `pause`, `recover`, or `unknown`.
- Rationale, supporting evidence, and linked alerts.
- Human actor or policy/automation version deciding.
- Approver if applicable.
- Next action, owner, and review timestamp.
- Post-action verification results.

Never overwrite earlier decisions to keep only the final state. If a phase pauses and later continues, preserve both records with their matching evidence. Keep records immutable; fix mistakes via linked correction events instead of rewriting history.

## 18. Example: Canary Latency Rises Without Crossing Recovery Threshold

Suppose `catalog-api` opens a 5% traffic canary. After 3 minutes, p95 latency rises from 140 ms to 210 ms; error rate matches baseline, CPU ticks up slightly, and cache hit ratio is low due to warm-up.

The team can:

1. Compare canary against control in the same region and across matching request types.
2. Check sample counts, cache warm-up, and metric ingestion lag.
3. Hold traffic at 5%, avoiding expansion to 25% without conclusive data.
4. Inspect database query latency and connection pools to locate latency sources.
5. If p95 settles back within limits and business outcomes hold across the window, record `continue` and expand per phase.
6. If latency keeps climbing or error rate crosses the pause threshold, hold the phase and dig deeper.
7. If recovery thresholds trip or severe business bugs appear, shift traffic back to the old version per plan.

Here, pausing is the right call while evidence is incomplete. Expanding merely because error rate hasn't spiked spreads performance degradation; rolling back immediately over minor warm-up latency can overreact to expected startup behavior.

## 19. Example: Data Bug Requiring Immediate Recovery

Suppose a new `billing-api` version records amounts in minor units (cents), while a legacy code path still interprets that field in major units. At 2% canary, the team spots invoices with wrong totals even though availability and latency look normal.

Required steps:

1. Trigger an immediate hard stop because data correctness is a mandatory gate.
2. Halt traffic expansion and disable the offending feature flag or write path if possible.
3. Scope affected invoices using release markers, audit logs, and operation IDs.
4. Verify whether the old version understands newly written data before rolling back code.
5. If compatible, shift traffic back to the old version while preserving needed schema changes.
6. If incompatible, hold a safe state and ship a hotfix/roll-forward.
7. Reconcile invoices and issue financial compensations if required.
8. Archive decision records, evidence, and recovery outcomes.

This shows why green infrastructure metrics never substitute for data correctness checks. Certain gates must act as absolute stop triggers regardless of low request error rates.

## 20. Pre- and In-Rollout Checklist

**Before rollout**

- [ ] Release gates and gate owners are defined.
- [ ] Baselines, SLOs, error budgets, and observation windows are recorded.
- [ ] Warning, pause, recovery, and critical stop thresholds have concrete values.
- [ ] Metrics are segmented by version, region/cohort, and key endpoints.
- [ ] Business invariants and data integrity checks are ready.
- [ ] Rollback, roll-forward, feature flag, and compensation options are evaluated.
- [ ] Old-version capacity is sufficient to reabsorb traffic if needed.
- [ ] Dashboards, alerts, logs, traces, and change markers are operational.
- [ ] Personnel authorized to pause, recover, and approve are assigned.

**During each phase**

- [ ] Sufficient samples and observation duration have elapsed.
- [ ] Error rate, latency, availability, and saturation remain within bounds.
- [ ] Business outcomes and data invariants pass.
- [ ] Dependencies, queues, and background jobs show no unexplained anomalies.
- [ ] Traffic weights and target scopes reflect actual state.
- [ ] Decision records log continue/pause/recover with supporting evidence.
- [ ] Paused phases have an explicit review deadline.

**After a recovery decision**

- [ ] Rollout has halted and blast radius is scoped.
- [ ] Recovery action aligns with schema/data compatibility.
- [ ] Traffic, workloads, and dependencies reach desired state.
- [ ] Post-recovery technical and business verification passes.
- [ ] Data, queues, and side effects are reconciled.
- [ ] Markers and decision records link back to the original deployment.

## 21. Common Mistakes

- **Deciding solely on CPU/memory:** misses business logic, data, or dependency failures.
- **Lacking baselines:** misattributes normal variance to release impact.
- **Setting thresholds without time windows:** reacts to brief spikes or catches sustained bugs late.
- **Watching only aggregate metrics:** masks failures in canaries, regions, or endpoints.
- **Increasing traffic before sample minimums:** expands blast radius without evidence.
- **Auto-rolling back on every alert:** worsens incidents when shared dependencies are failing.
- **Open-ended pauses:** leaves rollouts stranded without owners or next steps.
- **Treating availability as sufficient:** services return 200 while corrupting data or business results.
- **Rolling back code without checking data:** old versions may fail to parse new state.
- **Failing to log decision rationale:** hinders post-incident audits and policy improvements.
- **Letting automation run destructive actions unchecked:** exceeds approved bounds or sign-off controls.

Decisions to continue, pause, or recover must be prepared before rollout through explicit release gates, baselines, thresholds, and clear ownership. Across each phase, weigh runtime signals alongside business outcomes and data integrity; expand only on solid evidence, pause to verify uncertainty, and recover upon hitting stop conditions. Archiving decision records alongside change markers lets teams explain every action taken and improve release policies over time.
