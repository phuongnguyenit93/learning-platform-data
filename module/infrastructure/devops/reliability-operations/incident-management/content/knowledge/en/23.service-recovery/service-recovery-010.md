# Defining Conditions to Return to Mitigation

## Learning Objectives

After this lesson, learners can:

- Distinguish **active protective mitigation**, **recovery candidate**, and **full recovery**; explicitly define the safe baseline state to revert to if a recovery step triggers degradation.
- Define return-to-mitigation triggers from user impact, SLI/SLO, error budget burn, saturation, dependencies, data correctness, security, and rollout scope.
- Design **rollback / return criteria** with thresholds, durations, cohorts, measurement sources, owners, and concrete actions; separate hard stops from statistical checks requiring more samples.
- Distinguish rollback, roll-forward, failback, feature disable, traffic shift, rate limiting, and compensation; pick actions compatible with data states and side effects.
- Run canary/staged recovery steps, ramp traffic incrementally, and keep a proven return path to known-safe mitigation ready throughout.
- Prevent flapping via hysteresis, cooldowns, and evaluation windows without letting them delay responses to hard safety breaches.
- Verify mitigation actually took effect after reverting, monitor residuals, and decide whether to retry, hold mitigation, or hand off.
- Coordinate decisions in Incident Command, communicate accurately, and update runbooks/postmortems for **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Why Define Return-to-Mitigation Conditions Upfront?

During a payment incident, the team restored the API by cutting reconciliation worker concurrency and limiting secondary features. After 30 minutes, core metrics stabilized. The team began raising concurrency and re-enabling disabled features. As traffic grew, DB pool wait climbed quickly, the provider returned 429s, and checkout latency breached thresholds.

Without predefined return-to-mitigation criteria, teams risk pushing onward thinking "just a few more minutes will settle down," or debating who has authority to stop. Meanwhile, blast radius widens and the prior protective state may no longer be intact.

**Returning to mitigation** means restoring a service to an operating state known to be safer whenever a recovery step or new change raises risk past acceptable bounds. Depending on context, actions may include:
- Dropping traffic back to a verified level.
- Re-disabling a newly enabled feature or consumer.
- Restoring prior rate limits or concurrency caps.
- Shifting traffic back to a stable region/cluster.
- Switching to degraded mode or read-only mode.
- Pausing batches, replays, or resource-competing workers.
- Reverting artifacts/configs if data-compatible and safe.
- Holding the live system and applying a roll-forward fix if rollback poses higher risk.

Mitigation may leave some features degraded; it was chosen because it protects critical journeys while containing impact. Whenever testing recovery, teams must know **where to return**, what triggers the return, and how to prove mitigation is active again.

In the **Service Recovery** chapter, this serves four goals:

1. **Contain impact:** stop recovery attempts from widening or re-triggering the outage.
2. **Protect data state:** prevent rollbacks from losing committed writes, duplicating side effects, or breaking schema compatibility.
3. **Restore a known-safe state:** return traffic/configs/workloads to an evidence-backed safe baseline.
4. **Maintain operational control:** give the IC and executors unambiguous triggers, owners, actions, and verification rules.

> **Principle:** Before testing recovery, know what will force you to stop, which mitigation activates, who executes it, and which signal confirms mitigation took effect again.

### 1.1. Mitigation, Recovery, and Rollback Are Distinct States

| State | Goal | Example |
| --- | --- | --- |
| **Mitigated** | Reduce active impact using a known config/workload | Disable broken feature, cap workers, shift traffic |
| **Recovery candidate** | Test a change moving toward normal state | Route 5% traffic, raise concurrency one step |
| **Observing** | Evaluate change within defined scope and window | Track SLIs, dependencies, business outcomes |
| **Recovered** | Recovery criteria met within declared scope | Traffic and business outcomes stable |
| **Return to mitigation** | Halt recovery candidate and restore known-safe mitigation | Re-disable feature, cut traffic, restore caps |
| **Re-plan** | Choose a different recovery approach once stable | Roll-forward fix, reorder rollout |

Rollback does not always mean "reinstall the previous build." Where migrations altered schemas or side effects committed, reverting binaries can corrupt data. The goal is returning to safety—achieved via rollback, roll-forward, or mode shifts.

### 1.2. Lock the Return State Before Starting Recovery

A recovery plan must record:
- Active mitigation baseline, versions, and configurations.
- Traffic splits, concurrency/rate caps, feature flags, and worker states.
- Dependencies currently being shielded.
- Changed data/schemas and backward compatibility.
- Irreversible side effects.
- Commands/procedures to restore mitigation.
- Owners, execution permissions, and observers.
- Expected propagation time for mitigation to take effect.
- Signals proving safety has returned.

Without a reproducible return state, the team is not ready to expand recovery.

## 2. Classifying Return-to-Mitigation Triggers

### 2.1. Hard Safety Triggers

These require immediate action per policy without waiting for more samples or window close:
- Duplicate payments/charges/refunds or unauthorized financial side effects.
- Cross-tenant access, data leakage, or authorization bypasses.
- Committed data loss, corruption, or severe ledger mismatches.
- Older events overwriting newer states or breaking business-critical ordering.
- Stale workers writing after losing leases/fencing tokens.
- Recovery step expanding blast radius beyond approved limits.
- Losing control over traffic/workers or inability to halt changes.
- Loss of critical safety controls, audits, or telemetry creating unassessable risk.

When a hard trigger fires:
1. Halt the expanding recovery step.
2. Activate the predefined mitigation.
3. Preserve evidence and affected state.
4. Verify mitigation took effect.
5. Engage data/security/payment response tracks if needed.

Never wait out two 5-minute windows after confirming a duplicate charge or cross-tenant leak.

### 2.2. User-Impact Triggers

User signals triggering return to mitigation:
- SLIs/SLOs breaching defined stop thresholds.
- Error budget burn exceeding acceptable rates.
- p95/p99 latency breaching thresholds over consecutive chosen windows.
- Rising timeouts, failed checkouts, login failures, or request rejections.
- A critical cohort/region degrading despite healthy service-wide aggregates.
- Admission control rejecting excessive live demand.
- Breached business deadlines or falling final outcomes.

Always track denominators and scope. A 99.9% SLI over admitted traffic can hide 30% pre-service request rejections. Measure both successful service and rejected/deferred demand.

### 2.3. Capacity and Dependency Triggers

Recovery steps can overload infrastructure before user SLIs drop:
- DB pool wait, lock waits, or active connections exceeding guardrails.
- CPU, memory, thread pools, file descriptors, or network saturation.
- Provider 429/5xx, quota exhaustion, or rising `Retry-After` delays.
- Rapidly climbing queue age, in-flight age, retry backlogs, or DLQs.
- Circuit breakers tripping repeatedly.
- Abnormal cache misses or origin load spikes.
- Autoscaling lagging behind ramps, or failover heating remaining dependencies.

These are leading signals. Where saturation is known to cause imminent user errors, set triggers below SLI breach thresholds.

### 2.4. Data and Business Correctness Triggers

Latency is not the only return criterion. Watch for:
- Invalid order state transitions.
- Negative inventory or mismatched reservations/releases.
- Payment provider and local ledger reconciliation mismatches.
- Inverted event sequences.
- Backfills/replays producing duplicates or missing operations.
- Export count/checksum mismatches.
- Unmature business outcomes when the plan attempts to advance.

Some discrepancies can be isolated per cohort. Without reliable isolation, stop the related recovery step and hold mitigation.

### 2.5. Operational-Control Triggers

Returning to mitigation may also be necessary when:
- Actual running versions/configs cannot be determined.
- Rollout propagation diverges across instances.
- Authorized personnel to execute a stop are unavailable.
- Dashboards/telemetry cannot adequately evaluate the recovery candidate.
- The rollback path changed or broke.
- Handoff/coordination ownership is unclear.
- Concurrent unrelated changes prevent attributing impact.

Missing evidence does not prove failure—yet it provides zero justification to keep expanding a risky change.

## 3. Writing Actionable Return Criteria

### 3.1. Every Trigger Needs Six Elements

| Element | Question |
| --- | --- |
| **Signal** | Which metric/event triggers? |
| **Scope** | Which service, region, route, tenant, version, or job class? |
| **Threshold** | Exact numeric/condition cutoff? |
| **Duration / sample** | Immediate hard stop, or consecutive windows/samples? |
| **Action** | Who stops what and restores which mitigation? |
| **Verification** | Which signal proves mitigation took effect? |

Insufficient: "Roll back if latency gets bad."

Actionable:
- "If checkout p99 > 900 ms across two consecutive 3-minute windows in the canary cohort, halt traffic ramp, revert canary to 0%, and hold feature flag off; if p99 > 1,500 ms in any window, execute immediately."
- "If provider 429s > 5% over 2 minutes or `Retry-After` > 30s, revert worker concurrency to the logged mitigation baseline and pause the replay lane."
- "If a single confirmed duplicate capture occurs, stop all capture replays, hold operations in UNKNOWN/incident review, and reconcile with provider before resuming."

Thresholds are training examples; production uses live SLOs, load-test capacities, provider contracts, and business risks.

### 3.2. Separating Hard Triggers from Statistical Triggers

| Type | Example | Response |
| --- | --- | --- |
| Hard trigger | Duplicate charge, wrong-tenant access, committed data loss | Stop immediately; run mitigation/safety workflow |
| Fast operational trigger | DB pool wait hits hard cap, provider quota exhausted | Stop ramp or shed load per runbook |
| Statistical trigger | p99 degrades across 2–3 windows, error rate rises | Check scope/samples, then HOLD/return per criteria |
| Trend trigger | Queue age climbs steadily, retry amplification rises | Stop increasing load; inspect trend and capacity |
| Missing-evidence trigger | Critical telemetry drops, rollout state unclear | HOLD; do not expand recovery until evidence returns |

Never apply one "two consecutive windows" rule to every trigger. Safety invariants demand instant responses.

### 3.3. Use Both Absolute Thresholds and Baseline Deltas

Absolute thresholds guard SLOs and capacity caps. Baseline deltas catch early anomalies:
- p99 doubles vs. baseline.
- DB pool wait jumps 4× vs. same hour.
- Provider 429s triple vs. prior cohort.
- Queue age climbs steadily with flat arrivals.

Compare matched baselines by hour, traffic mix, region, route, and tenant tier—never peak against off-peak or mismatched cohorts.

### 3.4. Define Blast Radius and Automation Boundaries

Every trigger must clarify:
- Stop canary only, or turn off feature globally?
- Pause one queue, or all worker pools?
- Shift traffic back to one region, or shed total traffic?
- Auto-rollback, or IC approval required?
- Which reversible actions can run automatically vs. requiring human sign-off?
- Could automated action overload another dependency?

Automate only when triggers are reliable, actions are reversible, scopes are sharp, and flows are tested. Hard safety automation must fail safe, audit everything, and avoid single points of failure in dashboards.

## 4. Designing Known-Safe Mitigation and Return Paths

### 4.1. Mitigation Baseline

Describe mitigation baselines by concrete state—not "go back to how it was." Record:
- Artifact / build / version.
- Feature flags.
- Traffic routing / split.
- Worker concurrency / rate limits.
- Queue pause / resume states.
- DB pool / resource limits.
- Dependency / provider budgets.
- Region / zone health and failover states.
- Schema / data compatibility.
- Degraded / disabled capabilities.

Snapshot configurations before attempting recovery. If baselines evolve mid-incident, log new versions and rationales.

### 4.2. Executable Return Paths

Every return action needs:
1. Trigger and authorized activator.
2. Step ordering to prevent race conditions.
3. Pre-tested commands, APIs, or configuration steps.
4. Target scope and propagation time.
5. Fallback stop conditions if the return action itself fails.
6. Actual-state verification checks.
7. Partial-rollback handling.
8. Owners for dependencies and data reconciliation.

Never stop at "command returned success." Verify live traffic, effective config, worker states, and business outcomes.

### 4.3. Rollback, Roll-Forward, or Mode Switch?

| Scenario | Typically Appropriate Choice | Key Considerations |
| --- | --- | --- |
| New feature flag breaks flow without irreversible side effects | Disable flag / return to mitigation | Reversible with clean scope |
| New binary fails, schema backward-compatible | Roll back artifact | Older build runs safely |
| Destructive schema migration already applied | Roll-forward or compatibility fix | Old binary may crash on new schema |
| Corrupted data already written | Stop related writes, reconcile/repair | Binary rollback does not repair data |
| Provider overloaded by workers | Throttle/pause workers per quota | Code revert does not clear quota instantly |
| One region fails while another stays healthy | Controlled traffic shift / failover | Confirm receiving region capacity |
| External side effects already committed | Approved reconciliation / compensation | Config changes cannot unsend external effects |
| Actual state unclear | HOLD, freeze rollout, investigate | Never stack blind changes |

Rollback is a technical tool, not an end in itself. Pick whichever action cuts risk fastest while preserving data correctness.

### 4.4. Check Compatibility Before Rolling Back

Before reverting artifacts or schema-coupled configs:
- Can the older binary read current schemas?
- Can older consumers parse newer queued events/messages?
- Did the feature flag write records in a new format?
- Did migrations drop or rename fields?
- Did external side effects already emit?
- Are write paths still running mid-rollback?
- Must workers drain/pause before switching versions?
- Could partial rollback cause incompatible mixed versions?

Where compatibility is unverified, prefer pausing/limiting/disabling features or deploying a tested roll-forward fix.

## 5. Testing Recovery in Stages While Keeping Mitigation Ready

### 5.1. Staged Recovery

Reference sequence:
1. Hold verified mitigation baseline.
2. Pick one small change backed by a concrete hypothesis.
3. Apply to a bounded canary/cohort.
4. Verify `T_effective` and telemetry coverage.
5. Watch fast signals, service SLIs, business outcomes, and safety gates.
6. ADVANCE one step once exit criteria pass.
7. HOLD if samples lack or outcomes remain immature.
8. RETURN TO MITIGATION if any trigger trips.
9. Reconcile outcomes and update the recovery plan before retrying.

```mermaid
stateDiagram-v2
    [*] --> MITIGATED: known-safe baseline verified
    MITIGATED --> RECOVERY_CANDIDATE: IC approves scoped change
    RECOVERY_CANDIDATE --> OBSERVING: T_effective confirmed
    OBSERVING --> NEXT_STAGE: gates pass and sample matures
    NEXT_STAGE --> RECOVERY_CANDIDATE: next rollout step
    NEXT_STAGE --> RECOVERED: all scoped exit criteria pass
    RECOVERY_CANDIDATE --> RETURNING: hard or quantitative trigger
    OBSERVING --> RETURNING: regression or safety trigger
    RETURNING --> VERIFYING_MITIGATION: stop rollout and apply baseline
    VERIFYING_MITIGATION --> MITIGATED: actual state and outcomes verified
    VERIFYING_MITIGATION --> SAFE_FORWARD_STATE: baseline cannot be restored safely
    MITIGATED --> REPLAN: evidence and root cause reviewed
    SAFE_FORWARD_STATE --> REPLAN
    REPLAN --> RECOVERY_CANDIDATE: new hypothesis and approval
    RECOVERED --> [*]
```

Avoid bundling unrelated changes. Whenever possible, change one primary variable per step so impact stays interpretable.

### 5.2. Canaries and Traffic Ramps

Illustrative training ramp steps:
- 1% canary.
- 5%.
- 10%.
- 25%.
- 50%.
- 100%.

These numbers are not fixed rules. Canary sizing must generate observable samples while bounding blast radius. On low-volume services, 1% may yield too few requests—use synthetics or a deliberately selected cohort instead.

Each step requires:
- Appropriate minimum observation time.
- Sample/denominator targets.
- Cohort/control comparisons.
- Hard gates.
- Owner and decision timestamp.
- Return-to-mitigation triggers.
- Propagation and verification time.

### 5.3. Never Ramp Multiple Load Sources at Once

When restoring workers, avoid simultaneously:
- Raising concurrency.
- Removing rate limits.
- Enabling backlog replays.
- Turning on new features.
- Shifting traffic onto a recently failed-over region.

Combined loads compound and can overwhelm dependencies. Increase one lever at a time or follow a validated capacity plan.

### 5.4. Keep the Return Path Warm Throughout Rollout

Before every step:
- Confirm mitigation can still re-activate.
- Confirm permissions and on-call operators are present.
- Never delete baseline configs/artifacts before windows close.
- Keep feature-flag and traffic-routing controls live.
- Verify queues/workers can pause safely.
- Understand partial-rollback behavior.
- Record `T_apply`/`T_effective` and rollback execution time.

Never clean up fallback artifacts, delete flags, or archive mitigation runbooks just because one canary turned green.

## 6. Hysteresis, Cooldowns, and Preventing Flapping

### 6.1. Why Systems Flap

If a trigger fires at p99 > 500 ms and clears at p99 < 500 ms, readings oscillating around 500 ms cause continuous cycling:
- Enable recovery.
- Stop recovery.
- Return to mitigation.
- Retry recovery.
- Repeat identical changes without fixing the cause.

This creates config churn, muddies analysis, and prolongs outages.

### 6.2. Using Hysteresis

Hysteresis separates entry and exit thresholds. Example:
- RETURN TO MITIGATION if p99 > 900 ms across two 3-minute windows.
- Consider retrying recovery only once p99 < 500 ms across three consecutive windows with verified dependency headroom.
- Never re-enter recovery from a single sample dipping below 500 ms.

Values are examples; derive thresholds from live SLOs and capacity data.

### 6.3. Bounded Cooldowns

After returning to mitigation:
- Wait for propagation and verify actual state.
- Do not immediately retry the exact same change.
- Gather evidence explaining the regression.
- Re-attempt recovery only with a revised hypothesis or changed conditions.
- Set a review time so items do not stall indefinitely.

Cooldowns never delay hard safety responses—they simply prevent repeating unfixed recovery steps in a loop.

### 6.4. Hysteresis Never Replaces Hard Stops

Duplicate payments or data corruption never wait for two consecutive windows. Hysteresis applies to noisy/oscillating metrics evaluated over time; hard safety triggers need instant, separate response paths.

## 7. Quantifying Thresholds via SLIs, Burn Rates, and Capacity

### 7.1. Cohort-Based SLIs

Compute success rates with consistent cohorts and semantics:
- Successful eligible requests / total eligible requests.
- Never exclude rejected/deferred demand silently without reporting it.
- Count business outcomes only once mature.
- Segment by route/region/tenant tier where risks differ.

Example:
- Baseline checkout SLI: 99.8%.
- Canary checkout SLI: 98.9% across two sufficient windows.
- Control cohort remains 99.7%.

That divergence and scope can trigger returning to mitigation even while aggregate remains 99.5%.

### 7.2. Error Budget Burn Rates

Burn rate compares budget consumption speed against sustainable SLO pace. Use multi-window checks:
- Short windows catch sharp immediate harm.
- Long windows prevent overreacting to tiny blips.
- Hard user-impact thresholds override burn-rate statistics.

Never copy burn-rate numbers from another service; tailor them to your SLO window, budget, and impact.

### 7.3. Capacity Guardrails

Set thresholds safely below known saturation points:
- DB connections / pool waits.
- CPU / memory / GC.
- Provider quotas / 429s.
- Queue age / in-flight counts.
- Worker concurrency and retry amplification.
- Regional failover headroom.

Recovery steps can consume all headroom before SLIs visibly drop. Whenever burst/failover margin disappears, stop ramping before users hurt.

### 7.4. Comparing Canary Against Control

When using a control cohort:
- Match timestamps and workloads.
- Match route, region, and tenant tier.
- Track deltas in error rates and latency.
- Log traffic splits and sample counts.
- Ensure canary does not degrade control via shared dependencies.

Canary and control sharing one DB pool are not truly independent. If canary saturates the DB, control degrades too; watch resource-level signals to avoid misreading shared failures.

## 8. Decision Authority and Incident Command Coordination

### 8.1. Who Has Authority to Trigger Return to Mitigation?

Procedures must specify:
- IC authorizes halting rollouts and returning to mitigation.
- Executors perform pre-approved actions.
- Technical lead can trigger hard stops per runbook if unable to wait for the IC.
- Business/data/security owners engage whenever side effects or sensitive data are involved.
- Independent observer verifies actual state post-change.

Never leave an engineer debating stop permissions while a hard trigger is firing.

### 8.2. Responsibility Matrix

| Role | Responsibility |
| --- | --- |
| Incident Commander | Locks triggers, scope, decisions, escalation, and communications |
| Technical / Operations Lead | Assesses state, proposes actions, confirms effective state |
| Executor | Executes stop/rollback/traffic shifts per runbook |
| Signal Owner | Watches metrics, coverage, cohorts, and alerts |
| Business / Data Owner | Verifies business correctness and residuals |
| Security / Payment SME | Handles hard safety/data/financial events |
| Scribe | Logs `T_apply`/`T_effective`, triggers, decisions, evidence |
| Observer | Independently verifies post-action actual state |

### 8.3. Decision Flow

1. State signal, scope, timestamp, and confidence.
2. Check against approved triggers; classify hard vs. statistical.
3. Assess blast radius if continuing.
4. Pick mitigation action and execution order.
5. IC commands; executor runs and logs `T_apply`.
6. Signal owner confirms `T_effective` and actual state.
7. Reconcile user/business outcomes and residuals.
8. IC decides whether to hold mitigation, re-plan, or close.

Where pre-approved automation fires on a hard trigger, notify the IC immediately while preserving central command.

## 9. Hypothetical Case Study: Returning to Mitigation When Worker Load Causes Regression

> **All services, figures, thresholds, and timestamps here are hypothetical for training.** Never treat them as default production SLOs or policies.

### 9.1. Context

A checkout service suffered DB pool exhaustion when reconciliation workers ran alongside live traffic. The team mitigated by:
- Cutting worker concurrency from 80 to 20.
- Capping provider calls at 40 requests/sec.
- Pausing one replay lane.
- Keeping checkout traffic controlled at normal levels.

After 20 minutes, checkout SLIs and DB pool wait stabilized. The team tested recovery by raising worker concurrency from 20 to 35.

### 9.2. Approved Baseline and Triggers

Mitigation baseline:
- Worker concurrency = 20.
- Provider rate cap = 40 rps.
- Replay lane = PAUSED.
- Checkout traffic = 100% within defined admission control bounds.
- DB pool wait p95 < 25 ms.

Return triggers:
- DB pool wait p95 > 60 ms across two consecutive 2-minute windows: stop ramp and revert to concurrency 20.
- Checkout p99 > 900 ms across two 2-minute windows: return to mitigation.
- Checkout p99 > 1,500 ms at any time: immediate hard fast stop.
- Provider 429s > 5% over 2 minutes: throttle/pause workers.
- Duplicate payments or severe ledger mismatches: immediate hard stop.

Recovery exit criteria:
- Concurrency 35 holds across defined observation window.
- Checkout SLI ≥ 99.5%, p99 ≤ 700 ms.
- DB pool wait p95 ≤ 35 ms.
- Provider 429s within budget.
- Zero rising retry amplification and zero correctness issues.

### 9.3. Test Execution

| Time | Action / Signal | Outcome |
| --- | --- | --- |
| 10:00 | Mitigation baseline stable | Concurrency 20; DB wait p95 18 ms |
| 10:20 | Start recovery step | Raise concurrency to 35 |
| 10:22 | DB wait p95 | 42 ms; still below trigger |
| 10:24 | DB wait p95 | 67 ms; first window exceeds 60 ms |
| 10:26 | DB wait p95 | 72 ms; second window exceeds 60 ms |
| 10:26 | IC triggers RETURN TO MITIGATION | Halt ramp; executor restores concurrency to 20 |
| 10:27 | Provider 429 | 6.2%; replay lane remains paused |
| 10:29 | Config effective | Concurrency 20 confirmed across whole scope |
| 10:32 | DB wait p95 | 24 ms, trending down |
| 10:35 | Checkout p99 | 520 ms; SLI 99.7% |
| 10:40 | Business outcomes | Zero new mismatches/duplicates in mature scope |
| 10:45 | IC review | Hold mitigation, do not retry concurrency increase |

At 10:26, two consecutive DB pool wait windows breached the approved threshold. The team stopped recovery even though checkout p99 had not yet hit its hard cutoff—acting on a leading signal showing capacity headroom running out.

### 9.4. Verifying Mitigation Returned

The team did not rely merely on the concurrency command returning success. They verified:
- All worker instances report concurrency 20.
- Replay lane remains PAUSED.
- Provider rate cap remains 40 rps.
- DB pool wait p95 returned to 24 ms.
- Checkout p99/SLIs meet targets.
- No stale workers or config drift kept concurrency 35.
- Business outcomes and ledgers in mature cohorts show no new discrepancies.

`T_apply` for returning was 10:26; `T_effective` was 10:29 after propagation. The mitigation verification window began at 10:29, not 10:26.

### 9.5. Post-Return Decision

The IC holds mitigation and transitions recovery to RE-PLAN. The team investigates:
- Which worker class issues heavy DB queries?
- Is the connection pool shared with interactive checkout?
- Did provider 429s drive up retry amplification?
- Was concurrency 35 ever load-tested at peak traffic?
- Can we isolate pools/bulkheads or reduce per-job DB cost?

The next recovery attempt must alter the hypothesis—such as capping DB-heavy workers separately or optimizing queries—then canary again. Never retry concurrency 35 unchanged.

### 9.6. Timeline and Summary Calculations

Pre-recovery observation had 12,000 checkout requests over 20 minutes with 11,970 on-time:

```text
Baseline SLI = 11,970 / 12,000 * 100 = 99.75%
```

During the 6-minute recovery window:
- 3,600 requests.
- 3,540 on-time.
- SLI = 3,540 / 3,600 = 98.33%.
- DB pool wait p95 exceeded 60 ms across two 2-minute windows.
- Provider 429s hit 6.2%.

Post-effective mitigation over a 10-minute window:
- 6,000 requests.
- 5,982 on-time.
- SLI = 5,982 / 6,000 = 99.70%.
- p99 = 520 ms.
- DB pool wait p95 = 24 ms.
- Zero hard correctness triggers in mature cohorts.

These numbers show the recovery candidate caused regression while the mitigation baseline restored behavior within checked scope. They do not prove the root cause is fixed, so the IC holds mitigation and re-plans.

### 9.7. Communications

**When halting recovery:**

> While scaling worker load, database wait times exceeded defined thresholds across two consecutive windows. The team halted the recovery step and returned workers to prior limits to protect checkout transactions. We are inspecting processing costs and resource limits before attempting the next step.

**Once mitigation is verified:**

> Workers have returned to safe concurrency levels, and checkout and database metrics are back within monitored thresholds. The service continues operating with certain background tasks restricted; the team is planning next recovery steps after addressing the overload cause.

## 10. Returning to Mitigation by Change Type

### 10.1. Feature Flags or New Features

- Stop ramping and log cohorts/versions.
- Turn off flag across target scope.
- Confirm every instance received the flag state.
- Check side effects written prior to disable.
- Watch legacy request paths and dependencies.
- Keep off until new tests and triggers are ready.

If the feature wrote data in a new schema format, legacy paths may fail to parse it—add compatibility adapters or roll forward.

### 10.2. Workers, Queues, and Replays

- Pause replay/redrive lanes.
- Lower concurrency/rates back to baseline.
- Preserve logical operation states—never ACK/skip just to empty queues.
- Inspect in-flight jobs and worker leases.
- Reconcile UNKNOWN side effects.
- Retain retry budgets and DLQ owners.
- Confirm foreground capacity.

Never kill workers blindly mid-side-effect; use graceful pause/drain or fencing per semantics.

### 10.3. Routing, Failovers, and Regions

- Halt traffic ramps into the recovering region.
- Confirm healthy capacity in the receiving region.
- Shift traffic back to known-good healthy routes.
- Verify session affinity, DNS propagation, and connection draining.
- Avoid automatic failback while old regions stay degraded.
- Verify actual traffic distribution and dependency health.

Failbacks add sudden load onto recovering regions; require capacity gates and staged shifts.

### 10.4. Databases and Schemas

- Stop faulty migrations/write paths if safe.
- Never revert destructive schemas while binaries/data depend on them.
- Preserve backups and transaction evidence.
- Use compatibility layers or tested roll-forward migrations.
- Reconcile data and inspect locks/connections.
- Verify read/write paths before reopening traffic.

Swapping binaries never reverts mutated database rows.

### 10.5. Providers or External Dependencies

- Cut rates/concurrency to match quotas.
- Honor `Retry-After`.
- Pause non-critical workloads.
- Fail over to backup providers only when data/ordering/authorization semantics match.
- Reconcile UNKNOWN requests.
- Watch quota resets, circuit breakers, and provider health.

Never shift load to a backup provider without knowing its quotas and failure modes.

## 11. When Rollbacks Fail or Only Partially Succeed

### 11.1. Partial Return

Some instances return to mitigation while others keep running the recovery candidate. Actions:
- Freeze traffic expansion.
- Identify actual running instances/configs/versions.
- Lock a single safe state per cohort.
- Drain or isolate drifted instances.
- Block mixed-version traffic if schemas/protocols conflict.
- Explicitly document parts that failed to revert.

### 11.2. Mitigation Action Fails to Take Effect

If pausing workers succeeds at the CLI while workers keep running:
- Inspect queue leases, in-flight jobs, consumer groups, and live processes.
- Apply fencing / revoke tokens if needed.
- Block admission or isolate dependencies per runbook.
- Preserve evidence prior to force-terminating.
- Escalate if side effects cannot be guaranteed safe.

If traffic shifts do not take effect, inspect DNS, caches, connection pools, and load balancers. Never keep repeating the same command without inspecting effective state.

### 11.3. When Returning to the Old State Is Impossible

Old states may be unreachable when:
- Incompatible schema migrations completed.
- External providers committed side effects.
- Data migrations finished.
- Old regions lost capacity.
- Old certificates/secrets expired.
- Feature flags depend on newly written data formats.

In such cases, choose a **safe forward state**:
- Pause affected writes/traffic.
- Restrict capabilities.
- Deploy a roll-forward fix.
- Isolate cohorts.
- Switch to read-only/degraded mode.
- Reconcile/compensate with business approval.

Label this explicitly as a new mitigation—never misreport it as a completed rollback.

## 12. Post-Return Monitoring

### 12.1. Confirm Actual State

Monitor:
- Effective configs, versions, and feature flags.
- Actual traffic distribution and request volume.
- Worker concurrency, queue pause states, and in-flight jobs.
- DB/provider/resource headroom.
- SLIs, latency, errors, and rejected demand.
- Data correctness, operation ledgers, and reconciliation.
- Telemetry coverage and alert health.

Verify both execution and effectiveness: `T_apply` does not equal `T_effective`.

### 12.2. Mitigation Verification Window

Cover:
- Propagation time.
- Fast signals post-return.
- Business cohorts with maturity lag.
- Dependency retry/recovery cycles.
- Known failure triggers where relevant.

Avoid one fixed duration for every incident. Disabling an instant-error feature may clear service signals rapidly while business outcomes still mature. Scheduled batch bugs require watching the batch or handing off residuals.

### 12.3. Distinguish Mitigation Stable from Root Cause Fixed

- **Mitigation stable:** impact controlled within scope; service runs in degraded/limited mode.
- **Root cause fixed:** underlying defect resolved and proven via tests/evidence.
- **Recovery complete:** capabilities/SLIs/business outcomes meet target criteria.
- **Residual monitoring:** remaining risks/tasks handed off with owners and reopen thresholds.

Never claim "root cause fixed" merely because rollback turned metrics green. Rollback may simply avoid hitting the buggy path.

## 13. Runbook and Decision Record Templates

### 13.1. Return-to-Mitigation YAML Template

Training material only, not production configuration:

```yaml
service: checkout
purpose: "TRAINING_ONLY"
mitigation_baseline:
  artifact_or_version: "known-safe version/config"
  feature_flags: "recorded state"
  traffic_split: "recorded"
  worker_concurrency: "approved safe cap"
  provider_rate_limit: "approved quota"
  queue_state: "paused lanes listed"
return_triggers:
  hard:
    - duplicate_or_wrong_financial_effect
    - wrong_tenant_or_authorization_breach
    - committed_data_corruption
  quantitative:
    - signal: "checkout_p99"
      scope: "canary cohort"
      threshold: "service-defined"
      duration: "approved windows"
      action: "stop ramp and return traffic"
    - signal: "db_pool_wait_p95"
      scope: "shared database pool"
      threshold: "capacity guardrail"
      duration: "approved windows"
      action: "restore worker cap"
execution:
  stop_recovery: "freeze rollout and record actual state"
  return_action: "known-safe mitigation procedure"
  owner: "named executor"
  observer: "independent verification"
verification:
  effective_state: "config, traffic, workers, dependencies"
  business_outcomes: "mature cohort and reconciliation"
  telemetry: "coverage and freshness"
decision:
  incident_commander: "local incident policy"
  hold: "insufficient evidence"
  replan: "root cause or capacity change required"
audit:
  t_apply: "recorded"
  t_effective: "verified"
  trigger_evidence: "recorded"
  residual_owner: "required"
```

### 13.2. Decision Record Template

```text
Incident / recovery attempt / change ID:
Current mitigation baseline and effective state:
Recovery candidate / cohort / traffic split:
Trigger signal / scope / threshold / duration:
Observed value / sample / timestamp / telemetry coverage:
Hard trigger or statistical trigger:
Blast radius if recovery continues:
Decision: ADVANCE / HOLD / RETURN TO MITIGATION / RE-PLAN:
IC / executor / observer / business or security owner:
Stop action / return action / T_apply:
T_effective / actual config / traffic / worker state:
Service SLI / dependency / capacity / business outcomes:
Data reconciliation / side effects / residual:
Mitigation verification window / result:
Next review / recovery hypothesis / re-escalation:
```

### 13.3. Rollback Verification Template

```text
[ ] Recovery rollout stopped; no new cohort receives change.
[ ] Effective config/version/feature flag matches mitigation baseline.
[ ] Traffic routing and region distribution verified.
[ ] Worker/queue/concurrency/rate limits verified.
[ ] Dependency headroom and circuit breaker state verified.
[ ] No stale worker or config drift remains.
[ ] Business outcomes and side effects reconciled.
[ ] Telemetry coverage and alerts are healthy.
[ ] Residual work has owner and deadline.
[ ] IC records T_apply, T_effective and decision evidence.
```

## 14. Illustrative Queries and Metrics

Metrics and labels below are hypothetical examples. Confirm types, semantics, scope, cardinality, scrape/ingest lag, and retention first. Never run heavy queries on degraded systems.

### 14.1. Canary vs. Control Comparison

```promql
sum by (cohort) (
  rate(requests_failed_total[5m])
)
/
clamp_min(
  sum by (cohort) (
    rate(requests_total[5m])
  ),
  1e-6
)
```

Canary and control must share failure definitions, routes/workloads, and windows. Shared dependencies can degrade control too; pair with resource metrics.

### 14.2. p99 by Cohort

```promql
histogram_quantile(
  0.99,
  sum by (le, cohort, route) (
    rate(request_duration_seconds_bucket[5m])
  )
)
```

Check observation counts alongside percentiles. Never draw hard conclusions from tiny-volume p99s.

### 14.3. Capacity and Provider Pressure

```promql
max by (pool) (
  db_pool_wait_p95_seconds
)
```

```promql
sum by (provider, outcome) (
  rate(provider_requests_total[2m])
)
```

If provider counters count raw attempts, separate retries from logical operations. Rising call rates may reflect retry amplification rather than business demand.

### 14.4. Effective Configuration

```promql
max by (service, region, version) (
  effective_config_generation
)
```

Useful only if exporters report active runtime configs at process/traffic paths. Cross-check control-plane state with actual request labels; command acceptance does not prove convergence.

### 14.5. Hard Safety Signals

```promql
increase(confirmed_duplicate_financial_effect_total[5m])
```

If this increments, trigger safety workflows immediately without waiting out statistical windows. Verify metrics did not reset or drop series, and reconcile against ledgers.

## 15. Communication and Handoff

### 15.1. When Returning to Mitigation

> A recovery step caused resource indicators to exceed agreed thresholds. The team halted the rollout and reverted the service to its prior mitigation baseline to protect active transactions. Affected functions/tasks remain restricted while we investigate the cause and prepare the next recovery step.

### 15.2. When Mitigation Cannot Yet Be Fully Verified

> Actions to restore mitigation settings have been executed, though some instances/workers are still converging. The team is verifying actual runtime state and keeping related traffic limits in place until full scope safety is confirmed.

### 15.3. When Holding Mitigation and Re-Planning

> The service is stable under current mitigations. Our recent recovery attempt showed resource capacity cannot yet support target load; the team will adjust remediation and retry only once capacity evidence and clear stop conditions are verified.

### 15.4. Handoff

Handoffs must document:
- Mitigation baseline and effective state.
- Where the recovery candidate halted.
- Which trigger fired, values, and evidence.
- Which capabilities/tasks remain degraded.
- Dashboards/alerts and owners.
- Residual data/business reconciliations.
- Re-escalation thresholds.
- Preconditions and owners for the next recovery attempt.

Never say "rollback succeeded" solely because a command ran without verifying actual state.

## 16. Blameless Postmortems and Game Days

### 16.1. Postmortem Questions

- Were return-to-mitigation triggers defined before attempting recovery?
- Were thresholds grounded in SLOs/capacity/business risks or arbitrary guesses?
- Were any hard safety signals delayed waiting for statistical windows?
- Was the mitigation baseline reproducible and its effective state recorded?
- Were rollbacks compatible with schemas/data and external side effects?
- Did canaries hold adequate samples and represent target cohorts?
- Did shared dependencies pollute control cohorts?
- Did recovery steps change multiple variables simultaneously?
- Were hysteresis, cooldowns, and review times reasonable?
- Did actual state converge after return commands succeeded?
- Were there partial rollbacks or stale workers still writing?
- Why did the team retry the same step before fixing the underlying cause?
- Did handoffs name owners and re-escalation thresholds?

Never write "on-call rolled back too slowly" as the sole conclusion. Examine missing hard-gate alerts, unclear stop authority, unsaved mitigation baselines, or untested rollback procedures.

### 16.2. Verifiable Improvement Actions

| Finding | Improvement | Verification Method |
| --- | --- | --- |
| Missing concrete triggers | Return criteria with signal/scope/threshold/action | Tabletop presenting metrics requiring a stop/return call |
| Non-reproducible mitigation | Save baseline/config snapshots and runbooks | Game day restoring exact baseline |
| Binary rollback incompatible with schema | Compatibility matrix and roll-forward plans | Post-migration rollback test |
| Canary lacked samples | Sample floors and cohort plans | Low-volume canary test |
| Shared dependency skewed control | Resource-level signals and cohort isolation | Inject canary load sharing a DB |
| Flapping between recovery/mitigation | Hysteresis, cooldowns, review gates | Oscillate metrics around threshold |
| Return command ran, state lagged | Verify effective config/traffic/worker states | Staged rollout with propagation lag |
| Hard safety waited out window | Separate hard triggers from statistical windows | Inject duplicate/data mismatch |
| Stale workers kept writing | Pause/fencing/lease validation | Stale worker writes post-return |
| Handoff lacked residual owners | Decision record and handoff templates | Shift-change tabletop |

### 16.3. Return-to-Mitigation Game Day

In sandbox/staging or an approved scope:

1. Start from a saved mitigation baseline.
2. Launch a recovery canary on a small cohort.
3. Raise worker load until DB pool wait breaches its trigger.
4. Require observers to identify exact scope, samples, and timestamps.
5. IC orders RETURN TO MITIGATION.
6. Executor stops the ramp and restores concurrency/rate/feature states.
7. Delay config propagation on one instance to test partial-rollback detection.
8. Keep an older worker alive to verify fencing/lease blocks.
9. Inject a duplicate/data safety event to verify immediate hard stops without waiting out windows.
10. Reconcile actual configs, traffic, dependencies, SLIs, and business outcomes.
11. Draft communications, decision records, handoffs, and a blameless postmortem.

Never generate production load or real side effects without explicit authorization, scope, stop conditions, and approved rollback.

## 17. On-Call Checklist

- [ ] Current mitigation baseline captures artifact/config/flag/traffic/worker states.
- [ ] Recovery hypothesis and cohort locked.
- [ ] Hard safety, user impact, capacity, dependency, and correctness triggers classified.
- [ ] Every trigger specifies signal, scope, threshold, duration/sample, action, and verification.
- [ ] Hard triggers execute immediately without waiting out windows.
- [ ] Blast radius and return scope clearly bounded.
- [ ] Rollback, roll-forward, failback, or feature disable chosen per compatibility.
- [ ] Data migrations and external side effects evaluated.
- [ ] Mitigation path tested with clear owner and execution authority.
- [ ] Canary/staged rollout specifies samples, observation windows, and exit criteria.
- [ ] No unrelated variables changed simultaneously.
- [ ] Hysteresis/cooldowns never delay hard stops.
- [ ] On trigger breach, rollout froze and return action logged.
- [ ] `T_apply` and `T_effective` distinguished.
- [ ] Actual configs, traffic, workers, and dependencies verified.
- [ ] Checked for partial rollbacks, config drift, and stale workers.
- [ ] Business outcomes, data correctness, and side effects reconciled.
- [ ] IC logged decisions, evidence, residuals, and next recovery hypothesis.
- [ ] Handoff lists owners, deadlines, dashboards, and re-escalation thresholds.

## 18. Self-Check Exercises and Suggested Answers

**Exercise 1 – DB pool trigger.** DB pool wait p95 exceeds 60 ms across two 2-minute windows while checkout SLI still passes. Continue ramping?

**Hint:** No, if that is an approved trigger. Stop ramping and revert to safe worker caps; pool wait is a leading signal of shrinking headroom.

**Exercise 2 – Hard safety.** A confirmed duplicate capture appears. Wait another window to be sure?

**Hint:** No. Hard safety triggers stop immediately, preserve evidence, and trigger reconciliation/payment workflows.

**Exercise 3 – Vague trigger.** A runbook states "roll back if latency looks bad." What is missing?

**Hint:** Signal/metric, scope, threshold, duration/sample, exact action, owner, and effective-state verification.

**Exercise 4 – `T_apply` / `T_effective`.** Return command runs at 10:26; config propagation completes at 10:29. When does mitigation verification begin?

**Hint:** At 10:29 within converged scope, or per instance/region if convergence lags unevenly.

**Exercise 5 – Destructive schema.** New binary ran a backward-incompatible schema migration. Roll back binary right away?

**Hint:** No, if the old binary cannot read the new schema. Pause related writes, apply compatibility or roll-forward fixes, and verify data state.

**Exercise 6 – Feature flag.** A new feature errors out without irreversible side effects. Appropriate return action?

**Hint:** Stop ramping, turn off the flag in scope, verify propagation, and monitor user/dependency outcomes.

**Exercise 7 – Low-sample canary.** 1% canary got only 8 requests in 10 minutes; p99 is green. Enough evidence to advance?

**Hint:** No. Sample is too tiny; HOLD, extend duration/cohort carefully, or gather approved synthetic evidence.

**Exercise 8 – Shared dependency.** Canary and control share a DB; canary saturates DB, degrading both. Is cohort comparison alone enough?

**Hint:** Not independent. Watch resource-level signals, blast radius, and canary limits; STOP if shared dependencies are threatened.

**Exercise 9 – Hysteresis.** p99 oscillates 490–510 ms around a 500 ms threshold. What defense is needed?

**Hint:** Hysteresis with separate enter/exit thresholds, consecutive windows, and cooldowns—keeping hard stops separate.

**Exercise 10 – Cooldown.** One minute after returning to mitigation, retry the exact same concurrency without investigating?

**Hint:** No. Wait for propagation/verification, diagnose the regression, and retry only once hypotheses or conditions change.

**Exercise 11 – Provider 429.** Provider 429s pass 5% over 2 minutes. Should workers keep retrying quickly?

**Hint:** No. Throttle/pause workers, honor `Retry-After`, and protect quotas; fast retries amplify load.

**Exercise 12 – Aggregate SLI.** Global SLI is 99.8%, yet one canary region hits 98.0%. Decision?

**Hint:** Segment cohorts and assess blast radius. If the regional trigger breached, stop/revert that cohort; global averages cannot mask local failures.

**Exercise 13 – Traffic rejection.** SLI climbed after admission control dropped 40% of requests. Confirm recovery?

**Hint:** No. Track rejected/deferred demand and user journeys; success rates over admitted traffic mislead.

**Exercise 14 – Partial rollback.** 90% of instances reverted to mitigation while 10% stay on the recovery candidate. Report rollback done?

**Hint:** No. Freeze rollout, isolate/revert remaining instances, verify actual configs, and check mixed-version compatibility.

**Exercise 15 – Worker pause.** Pause queue succeeded, yet an in-flight worker keeps writing. What to inspect?

**Hint:** Leases, in-flight states, fencing tokens, and side effects. Never kill blindly; stop safely and reconcile active work.

**Exercise 16 – Region failback.** Recovered region lacks headroom for full traffic yet. Shift 100% traffic back?

**Hint:** No. Use canary/staged shifts, capacity gates, and dependency monitoring; keep the current region ready as a safe fallback.

**Exercise 17 – Rollback does not undo side effects.** Partner received a webhook prior to rollback. Did rollback cancel that webhook?

**Hint:** No. External side effects already committed; reconcile and apply business-approved compensation if needed.

**Exercise 18 – Hard vs. statistical triggers.** Give one example of each.

**Hint:** Hard: confirmed duplicate payment. Statistical: p99 exceeding 900 ms over two 3-minute windows. The first stops immediately; the second follows approved sample/window rules.

**Exercise 19 – Mitigation stable.** Post-return, SLIs look green while one feature stays off. Is the service fully recovered?

**Hint:** Confirm recovery only within declared scope/limits. The disabled feature is a residual/degraded capability needing an owner and recovery plan.

**Exercise 20 – Roll-forward.** Binary rollback is unsafe due to schema changes. What may be safer?

**Hint:** Restrict affected writes/features, apply tested compatibility or roll-forward fixes, and verify data state.

**Exercise 21 – Missing telemetry.** Canary dashboards drop data right after recovery starts. Keep ramping?

**Hint:** No. HOLD/return per policy since verification control is blind; check telemetry and independent sources.

**Exercise 22 – Capacity headroom.** SLIs still pass while the DB sits 2% away from saturation. Advance?

**Hint:** No, if headroom sits below guardrails. Halt ramp/revert caps to preserve burst and failover margin.

**Exercise 23 – Case arithmetic.** 5,982 on-time out of 6,000 requests post-mitigation. What is the SLI?

**Hint:** 5,982 / 6,000 × 100 = **99.70%**.

**Exercise 24 – Writing status updates.** Draft a message when recovery halted and the service returned to mitigation.

**Hint:** "A recovery step pushed database wait times past defined thresholds. The team halted the rollout and restored safe worker limits; checkout currently meets monitored criteria. Certain background tasks remain restricted while we investigate the cause prior to the next attempt."

---

**Key Takeaway:** **Defining conditions to return to mitigation** means keeping a reproducible known-safe state and sharp triggers ready to halt recovery before impact spreads. Triggers require signal, scope, threshold, duration/sample, action, and verification; hard safety breaches stop immediately. Pick rollback, roll-forward, feature disable, or traffic shifts based on data compatibility and side effects. Post-return, verify `T_effective` and actual runtime state, reconcile business outcomes, hold mitigation as needed, and retry only under a revised hypothesis. The IC logs evidence, residuals, owners, and reopen thresholds so recovery can proceed safely.
