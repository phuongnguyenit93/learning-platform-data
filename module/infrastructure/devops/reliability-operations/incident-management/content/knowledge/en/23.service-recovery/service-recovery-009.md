# Monitoring Over Windows Matched to Incident Characteristics

## Learning Objectives

After this lesson, learners can:

- Distinguish when a change was requested, when it took effect, when observation started, and when the Incident Commander confirms recovery.
- Choose **observation windows** based on failure mechanisms, recurrence frequency, traffic volume, sample size, measurement lag, business deadlines, batch schedules, and dependency cycles.
- Design multi-tier observation windows covering instant signals, SLIs/SLOs, delayed business outcomes, and periodic tasks.
- Establish baselines, cohorts, denominators, maturity lag, and telemetry reliability; recognize how "no data" differs from "zero errors."
- Define criteria for ADVANCE, HOLD, EXTEND, STOP, ROLLBACK, and recovery confirmation; avoid closing too early or keeping incidents open indefinitely over an unrelated counter.
- Coordinate on-call responders, SMEs, observers, and communications during enhanced monitoring.
- Author observation plans, runbooks, blameless postmortems, and game days for **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Why Must Post-Mitigation Monitoring Fit the Incident?

After rolling back an API release, error rates may normalize within minutes. Yet if the bug only triggers during a 30-minute batch job or hourly enterprise load spikes, 5 green minutes prove nothing.

Other failures appear only when:
- Caches lose warm state after some time.
- Connection pools saturate during a traffic surge.
- Retry queues hit their next scheduled retry window.
- A delayed webhook breaches a business deadline.
- Scheduled reconciliation jobs run.
- Failover shifts load to another region.
- Writes finish while reconciliation findings arrive late.

An **observation window** is an intentional timeframe during which the team watches selected signals after a mitigation or fix takes effect. The window must be long enough for the failure mechanism to resurface and required outcomes to mature, while remaining tied to concrete risks and decisions.

Pick too short a window and the team declares recovery before the next failure cycle hits. Pick an overly long window without exit criteria and responders burn out, blurring recovery verification with routine operations.

In **DEVOPS_INCIDENT_MANAGEMENT**, post-mitigation monitoring answers three questions:

1. **Is impact still happening?** Are affected users and journeys still hitting errors?
2. **Could the trigger recur under relevant conditions?** Will load, batches, retries, failovers, dependencies, or data reproduce the failure mechanism?
3. **Is evidence sufficient to confirm and hand off?** Have telemetry, business outcomes, and delayed workloads been verified across an appropriate window?

> **Principle:** Never pick "30 minutes" or "1 hour" out of habit. Derive duration from how the incident occurs, how it is measured, outcome maturity lag, and the business cycles you must verify.

### 1.1. Distinguishing Key Timestamps

| Timestamp | Meaning | Why Track It |
| --- | --- | --- |
| `T0` | Incident started per available evidence | Baseline for duration and impact |
| `T_detect` | Team detected / received alert | Measures detection latency |
| `T_mitigate` | Mitigation started or completed per internal definition | Separates action from effectiveness |
| `T_apply` | Change requested / deployed | Logs operational action |
| `T_effective` | Change actually took effect on relevant traffic/workload | True starting point for judging effectiveness |
| `T_observe_start` | Start of defined observation window | Avoids counting propagation delay as verified time |
| `T_observe_end` | Planned or extended end of window | Confirms sufficient cycles and samples |
| `T_recovered` | IC confirms recovery criteria passed within scope | Evidence-backed recovery milestone |
| `T_handoff` | Residual items transferred to operations owner | Prevents post-incident ownership gaps |

`T_apply` and `T_effective` can diverge significantly. If routing updates at 10:00 while DNS/cache propagation takes 4 minutes, traffic shifts at 10:04. Never count those 4 minutes of propagation as 4 minutes proven under the new config.

`T_observe_start` equals or follows `T_effective`, depending on how long all instances, regions, queues, or cohorts take to converge. For regional rollouts, track `T_effective` per region and conclude only for regions actually running the change.

### 1.2. An Observation Window Is Not a Simple Stopwatch

A useful window specifies:
- **Scope:** service, journey, region, tenant tier, version, queue, or job class.
- **Hypothesis:** which failure mechanism could recur?
- **Signals:** leading indicators, user outcomes, business outcomes, and safety signals.
- **Maturity lag:** how long after a request/job occurs can its final result be known?
- **Coverage:** which workloads or cycles must occur during this window?
- **Sample requirement:** how many requests, jobs, or events are needed to conclude?
- **Decision rules:** exact triggers to advance, extend, halt, or confirm?
- **Owner:** who watches, who decides, and who receives handoff?

Without these elements, "monitored for 30 minutes" says nothing about what was actually verified.

## 2. Start from the Incident Mechanism, Not a Minute Count

### 2.1. Classifying How Failures Manifest

| Incident Type | Manifestation | What the Window Must Cover |
| --- | --- | --- |
| Continuous | High errors/latency on every request | Several consecutive short windows with enough samples |
| Intermittent / bursty | Spikes in bursts rather than continuously | Historical recurrence interval, burst patterns, multiple cohorts |
| Load-dependent | Fails only at peak / high concurrency | Peak or controlled representative load |
| Scheduled | Batches, crons, settlements, backups, rotations | At least the relevant cycle; often more than one cycle |
| Resource-age-based | Expiring caches, tokens, connections, certs, leases | Time through the next expiry/refresh event |
| Dependency-driven | Provider throttling, DNS, regional failover | Call cycles, quota resets, retries, dependency recovery |
| Data-driven | Mismatches surfaced only post-aggregation/reconciliation | Time for data to arrive, process, and reconcile |
| Cohort-specific | Only one tenant, region, version, or transaction type affected | Dedicated window and samples for that cohort |
| Human-process-driven | Errors during rotation, deploy, handoff, or shift change | Next execution of that workflow and handoff check |

Not every incident requires waiting a full day. A misconfiguration returning 500 on every request can be verified quickly once effective across representative traffic. A weekly job failure needs another approach: controlled simulation/testing of the trigger, verifying leading signals, and handing off multi-day monitoring to a named owner.

### 2.2. Write Falsifiable Hypotheses

Weak example: "Watch to see if the system stays stable."

Strong examples:
- "After lowering worker concurrency, DB pool wait p95 must stay under threshold during peak hours; queue age must not climb, and checkout SLI must hold."
- "After fixing the consumer, the next two reconciliation runs must emit zero duplicate payments, zero rising UNKNOWNs, and finish within SLA."
- "After DNS/routing updates, every region must resolve the new endpoint; zero requests hit the old target past propagation."
- "After cache restoration, miss rates and origin load must stay stable across at least one full TTL/refresh cycle."
- "After fixing certificate rotation, the next refresh must succeed with zero TLS handshake failures."

A strong hypothesis states:
1. What changed?
2. Which signals prove effectiveness?
3. Across which workload/cohort?
4. When can outcomes be evaluated?
5. What forces a stop or extension?

### 2.3. Distinguish Symptoms, Mechanisms, and Impact

- **Symptoms:** p99 climbs, 5xx rises, queue age grows.
- **Mechanisms:** connection pool exhaustion, synchronized retries, cache stampede, batch lock contention.
- **Impact:** delayed payments, stale orders, blocked user logins.

Monitoring only technical symptoms can miss delayed business impact—such as APIs returning 200 while payment statuses fail to sync until reconciliation runs. Track both mechanisms and business outcomes.

## 3. Designing Signal Tiers and Maturity Times

### 3.1. Fast Signals

Fast signals surface within seconds or minutes:
- 5xx / timeouts, connection resets, queue rejections.
- p50 / p95 / p99 latency.
- CPU, memory, thread/worker saturation.
- DB connection pool waits, lock waits, active connections.
- Queue depth, in-flight, consumer lag.
- Provider 429/5xx, circuit breaker states.
- Health checks, heartbeats, routing/version distribution.

These detect early recurrences and halt unsafe changes quickly, yet cannot confirm business recovery when final outcomes lag.

### 3.2. Service Signals

Service signals track steady system behavior over time:
- Arrival and completion rates.
- Queue oldest age, retry backlogs, DLQs.
- Throughput by job class/tenant/region.
- Connection churn, cache hit/miss, autoscaling lag.
- Error budget burn rates over appropriate windows.
- Dependency quotas and recovery times.

Verify whether metrics index by event time or ingest time. When telemetry lags, a just-ended window may still lack complete data.

### 3.3. Business Outcomes

Examples:
- Confirmed payment capture/authorization.
- Accurate order state transitions.
- Matching inventory reservations/releases.
- Successful login/session creation and usage.
- Partner-accepted webhooks.
- Exports/reports with complete counts and checksums.
- Customer requests completing prior to deadlines.

Business outcomes often carry maturity lag. A 10:00 request with a 5-minute deadline and 2-minute ingest lag cannot be reliably classified until around 10:07, depending on real pipeline semantics. Never treat an unfinalized request as successful simply because no failure event appeared yet.

### 3.4. Safety and Correctness Signals

Some signals demand immediate action without waiting for windows:
- Duplicate payments / side effects.
- Cross-tenant data access.
- Lost or corrupted committed data.
- Authorization bypasses.
- Ordering or state corruption.
- Stale fencing tokens still writing.
- Severe reconciliation mismatches.

These are hard stop signals. Long observation windows must never delay action on data safety or security breaches.

### 3.5. Signal Maturity Table

| Signal | Observable When | Mature When | Appropriate Decision |
| --- | --- | --- | --- |
| CPU / pool wait | Near real-time | Scrape/aggregation lag | Early warning / stop |
| HTTP 5xx | Upon request completion | Post-ingest / aggregation | Fast service gate |
| p99 latency | Enough requests in window | Sufficient non-sparse samples | Performance gate |
| Payment final status | Post-provider response/callback | Post-reconciliation lag | Business gate |
| Webhook accepted | Post-partner response | Post-retry / deadline window | Integration gate |
| Batch reconciliation | During batch run | Post-batch and downstream sync | Periodic gate |
| Data mismatch | During reconciliation | Complete data and watermarks | Correctness gate |
| Certificate refresh | At rotation time | Post-handshake across clients/regions | Lifecycle gate |

A metric can show "green" before maturing. Dashboards should separate `PENDING`, `MATURE`, `MISSING`, and `INVALID` rather than binary green/red.

## 4. Choosing Observation Windows via Measurable Constraints

### 4.1. Windows Must Cover Every Verification Factor

Determine minimum durations:
- `W_signal`: time for the failure signal to have a chance to recur.
- `W_sample`: time to gather sufficient samples.
- `W_latency`: deadline + processing + ingest/reconciliation lag.
- `W_periodic`: batch, cron, refresh, rotation, or quota reset cycles.
- `W_dependency`: dependency retry/failover/recovery cycles.
- `W_business`: critical business or cohort cycles.

Conceptual planning model:

```text
W_required = max(
  W_signal,
  W_sample,
  W_latency,
  W_periodic,
  W_dependency,
  W_business
)
T_observe_end = T_observe_start + W_required
```

This combines constraints rather than replacing risk judgment. Multiple independent cycles or rare bugs may require longer observation or controlled testing for stronger evidence.

### 4.2. Based on Historical Recurrence Intervals

If an error previously recurred every 20–25 minutes as retry queues grew, a 5-minute window misses that trigger. Options:
- Observe at least two expected recurrence intervals under natural load.
- Monitor retry/queue leading signals throughout the wait.
- Run controlled replays/load tests in appropriate environments if natural load will not hit soon.
- Document explicitly if the trigger condition never appeared; never claim verified without it.

For scheduled bugs, match real cadences: 30-minute batches, 60-minute token refreshes, daily certificate rotations, end-of-day settlements. Observing 10 minutes post-deploy proves nothing about a daily job.

### 4.3. Based on Probability of Observing Rare Errors

If independent events occur at average rate `lambda` events/minute, a simple Poisson model gives the probability of zero events in `W` minutes:

```text
P(no event in W) = exp(-lambda * W)
P(at least one event) = 1 - exp(-lambda * W)
W for 95% chance of >= 1 event = -ln(0.05) / lambda
                                  approx 3 / lambda
```

For example, averaging 1 event every 20 minutes (`lambda = 0.05/min`) requires roughly 60 minutes for ~95% chance of seeing at least one event under this model.

Limitations:
- Real faults often burst/cluster rather than occurring independently.
- Rates shift with traffic and time of day.
- Zero observed events does not prove zero probability.
- Cannot be applied blindly to dependent events or sampled telemetry.

Use the model as a historical guide, never a mathematical guarantee.

### 4.4. Based on Sample Size for Success Rates

SLI rates like on-time success need adequate denominators. With 100 requests, one failure swings the rate sharply; with 10 requests, p99 is nearly meaningless.

Simple sample-size approximation for proportion `p` with margin of error `E` at ~95% confidence:

```text
n approx z^2 * p * (1 - p) / E^2
z = 1.96 for an approximate 95% confidence level
```

Training example: for expected `p = 0.99` and margin `0.005` (0.5 percentage points), the approximation gives ~1,522 independent observations. Use this only as a rough starting point; apply Wilson/exact intervals for formal reports and enlarge samples when requests are correlated, traffic varies, or cohorts split.

For p99 latency:
- Gather enough observations for meaningful 1% tail points.
- 100 samples put roughly 1 observation in the top 1% tail, creating wild variance.
- Segment cohorts by route/region/tenant where mechanisms differ.
- Pair histogram buckets with raw exemplars/traces where available.
- Never claim stable p99 under low traffic or tiny scrape windows.

### 4.5. Based on Deadlines and Ingest Lag

Suppose:
- Business deadline: 5 minutes from request start.
- Assumed max event processing lag: 2 minutes.
- Aggregation/reporting lag: 1 minute.

A cohort ending at 10:00 matures roughly around 10:08. Deciding at 10:02 leaves many requests PENDING. You must:
- Track event time and outcome maturity.
- Wait for cohorts to mature before finalizing SLIs.
- Monitor leading signals while waiting.
- Never count PENDING as success or failure if semantics disallow it.

### 4.6. Based on Batch Schedules and Business Cycles

Windows should cover relevant operational events:
- One or more batch runs.
- One reconciliation/settlement cycle.
- A representative traffic peak or tenant cohort.
- An autoscaling scale-up/scale-down cycle.
- A token/certificate/cache refresh.
- A provider quota reset or retry schedule.
- A shift handoff/rotation if the incident involved operational procedures.

For 24-hour cycles where keeping Incident Command active 24 hours makes no sense, split cleanly:
1. Confirm fast signals and service recovery.
2. Hand off enhanced monitoring to operational owners.
3. Track long batches/cycles with dedicated alerts, owners, and explicit reopen criteria.

Never keep an IC paged endlessly just waiting for a daily batch when risk can be handed off cleanly under control.

## 5. Layering Observation Windows

### 5.1. Fast Guard Window

Goal: detect immediately if mitigation worsens things or the trigger remains live.

Examples:
- 1–5 minutes for pool wait, 5xx, saturation.
- 5–15 minutes for latency and throughput given sufficient volume.
- Continuous watching of hard safety signals.

Do not treat example durations as fixed defaults. Fast windows depend on scrape intervals, traffic rates, propagation, and failure-manifestation speed.

### 5.2. Service Behavior Window

Goal: confirm SLIs, capacity, and dependencies hold across consecutive windows.

Examples:
- 15–30 minutes when failures recur in bursts.
- Spanning traffic ramps/dips and autoscaling.
- Measuring arrival/completion rates, retries, queue age, and error budget burn.

If a service receives traffic only once an hour, 30 idle minutes prove nothing about stability.

### 5.3. Business Outcome Window

Goal: wait for final outcomes of requests/jobs, callbacks, and reconciliations.

Examples:
- 5-minute business deadline + 2-minute ingest lag.
- 15-minute webhook retry window.
- 30-minute batch settlement.
- Post-completion export checksum validation.

With varied outcome latencies, use separate per-cohort windows rather than forcing fast journeys to wait behind the slowest batch.

### 5.4. Periodic / Soak Window

Goal: cover conditions appearing on schedules or via resource accumulation.

Examples:
- Two batch cycles if the incident involved batches.
- One cache TTL/refresh cycle.
- One token/certificate rotation.
- One autoscaling up/down cycle.
- One representative peak period.

One lucky run proves little; required cycle count reflects criticality, risk, and historical failure patterns.

### 5.5. Enhanced Monitoring After `T_recovered`

Once the IC confirms recovery, residual risks may persist. Handoffs need:
- Dashboards/alerts and runbook links.
- Named primary and backup owners.
- Incident reopen / escalation thresholds.
- Pending residual jobs / data reconciliations.
- Required follow-up duration/cycles.
- Customer/stakeholder communication triggers if needed.

Enhanced monitoring is not indefinite Incident Command—it is structured operational ownership with clear exit criteria.

## 6. Baselines, Cohorts, and Comparison Conditions

### 6.1. Baselines Must Be Comparable

Match against:
- Same day-of-week / hour-of-day where seasonal traffic exists.
- Same route, region, tenant tier, and job class.
- Same workload type (interactive, batch, internal).
- Same SLI definitions and deadlines.
- Same sampling/aggregation pipelines.

Never compare peak traffic to midnight traffic and declare p99 improved. If recent baselines were polluted by a long incident, pick a clean prior period and note it.

### 6.2. Segment Cohorts to Prevent Aggregates from Masking Errors

A 99.9% aggregate SLI can mask a 100% broken small region or tenant. Consider segmenting by:
- Region / zone.
- API route or user journey.
- Service version / configuration.
- Tenant tier or SLA cohort.
- Job class / priority.
- Dependency / provider.
- New vs. existing sessions where relevant.

Never put high-cardinality raw user IDs, order IDs, or tenant IDs into metric labels. Use access-controlled structured logs, traces, and audits for deep dives.

### 6.3. Traffic Mix Shifts

Post-mitigation routing may push traffic to another region or shed heavy requests. Aggregate SLIs look cleaner solely because the denominator/mix changed.

Track:
- Traffic shares by region/version/cohort.
- Request volumes and operation mixes.
- Admission control / rejection counts.
- Sampling / telemetry coverage.
- Dropped or deferred demand rates.

A green SLI achieved by rejecting most requests is not recovery. Measure both **successful service** and **rejected/deferred demand**.

### 6.4. No-Data Is Not Zero

When metric series disappear:
- Target may be down.
- Exporter/scraper may be failing.
- Labels may have changed.
- Ingestion pipelines may lag.
- Queues may simply lack traffic.
- Dashboards may render nulls as zero.

Distinguish five gate states:
- **PASS:** complete data within threshold.
- **FAIL:** complete data breaching threshold.
- **PENDING:** outcomes not yet mature.
- **MISSING:** data failed to arrive.
- **INVALID:** wrong schema, denominator, or scope.

Only PASS clears a gate. MISSING/INVALID require HOLD or an approved alternate source.

## 7. Window Start, Extension, and Exit Criteria

### 7.1. Start Conditions

Before starting the clock:
1. Change is effective across the intended scope.
2. Routing/replicas/queues have converged or track per-scope `T_effective`.
3. Telemetry is active and coverage verified.
4. Baselines, SLIs, hard gates, and cohorts are locked.
5. All outcome maturity lags are accounted for.
6. Owners, observers, and IC know expected start/end times.
7. Stop conditions and rollback paths are ready.

If a rollout reached only 80% of instances, state 80% scope and track the remaining 20% separately. Never use an observation window to gloss over incomplete config convergence.

### 7.2. ADVANCE or Conclude on Schedule

A window can conclude when:
- All hard safety gates PASS.
- Service SLIs meet thresholds across required consecutive windows.
- Samples are sufficient and denominators valid.
- Cohort business outcomes are mature.
- Required periodic tasks/cycles succeeded.
- No worsening trends appear in retries, queue age, dependencies, or residuals.
- Telemetry coverage passes.
- Residual work has owners and handoff criteria.

You do not need to verify every imaginable metric—only the hypotheses and risks defined in scope, while noting unverified areas explicitly.

### 7.3. HOLD and EXTEND

HOLD when:
- Samples remain insufficient.
- Outcomes remain PENDING due to deadline/ingest lag.
- A batch or scheduled cycle has not yet executed.
- Traffic does not yet represent the target cohort.
- Telemetry is MISSING/INVALID.
- Dependencies have not cleared a recovery/retry cycle.
- SLIs pass while showing adverse trends or high variance.

EXTEND must record:
- Specific reason and unverified hypothesis.
- Which signal/cycle we are waiting to observe.
- Extension duration and next review timestamp.
- Named owner during the wait.
- Criteria to stop or transition to enhanced monitoring.

Never extend merely "to feel safer" without naming a concrete risk or upcoming evidence event.

### 7.4. STOP and ROLLBACK

Halt or roll back immediately when:
- Any hard safety gate breaches.
- User/business SLIs breach stop thresholds.
- Error budget burn exceeds acceptable rates.
- DB/provider/queue saturation threatens live foreground traffic.
- Duplicates, data mismatches, wrong-tenant reads, or auth bugs appear.
- A recent change clearly correlates with degradation.
- Telemetry loss blinds safety checks without an alternate verification source.

Rollback cannot always reverse committed side effects. The IC and owners must pick safe containment actions, preserve evidence, and verify actual post-rollback state.

### 7.5. `T_recovered` and Handoff

`T_recovered` marks when the IC confirms:
- Impacted scope has been verified.
- In-scope recovery criteria are met.
- Required windows completed or residuals handed off per policy.
- Owners and escalation thresholds are explicit.

You may confirm **service recovered** while **residual processing remains under enhanced monitoring**. Communications must separate those two states rather than claiming "everything is finished."

## 8. Planning Observation Schedules and Assigning Roles

### 8.1. Observation Plan

Minimal plan structure:

| Field | Example Content |
| --- | --- |
| Incident / scope | Service, region, journey, cohort |
| Hypothesis | Failure mechanism being checked against recurrence |
| `T_effective` | When the change actually applied |
| Planned window | Start, end, duration rationale |
| Fast signals | Errors, latency, saturation, health |
| Service signals | SLI, throughput, retries, queue age |
| Business signals | Outcomes, deadlines, reconciliation |
| Periodic events | Batches, refreshes, rotations, peaks |
| Sample / denominator | Sample floor and scope |
| Maturity lag | Deadline + ingest/reconciliation lag |
| Hard gates | STOP conditions |
| Exit criteria | Confirmation rules |
| Owner / observer | Who watches and who decides |
| Handoff | Residuals, dashboards, escalation |

### 8.2. Role Separation

- **Incident Commander (IC):** locks scope, duration, and HOLD/EXTEND/STOP/`T_recovered` decisions.
- **Operations / Technical Lead:** explains system state, `T_effective`, dependencies, and rollback.
- **Signal Owner:** watches dashboards/alerts and checks telemetry coverage.
- **Business / Data Owner:** verifies business outcomes, cohorts, and deadlines.
- **Scribe:** logs timeline, samples, decisions, evidence, and rationale.
- **Handoff Owner:** accepts residual monitoring once Incident Command ends.

One responder may fill multiple roles in small incidents, while decisions and evidence remain explicit.

### 8.3. Update Cadence

Align cadence to signal speed:
- Fast guardrails: continuous or every few minutes.
- Service SLIs: every 5–15 minute window with adequate samples.
- Business outcomes: as cohorts mature.
- Periodic tasks: after each run and reconciliation finish.
- Stakeholder updates: per impact shifts, major milestones, and agreed cadence.

Never send an "all green" update before required batches run or telemetry matures.

## 9. Hypothetical Case Study: Choosing a Window for Provider Bursts and Periodic Reconciliation

> **All services, figures, thresholds, schedules, and decisions here are hypothetical for training.** Never copy directly as production SLOs or policies.

### 9.1. Context

A payment API hit 429 errors and latency spikes whenever reconciliation workers ran alongside checkout traffic. The team lowered worker concurrency, tuned provider rate limits, and verified the new config took effect.

Known characteristics:
- Provider errors historically surfaced in bursts roughly every 20–25 minutes.
- Reconciliation jobs run every 30 minutes.
- Payment outcomes have a 10-minute business deadline.
- Assumed max ingest/reconciliation reporting lag is 2 minutes post-deadline.
- Normal traffic during the window averages ~240 requests/min.
- Baseline on-time SLI is 99.7% with p99 430 ms; training thresholds are min SLI 99.5% and max p99 500 ms.
- Hard safety: zero new duplicate captures; wrong payment/order links or severe ledger mismatches trigger immediate STOP.

### 9.2. Computing the Window

The team evaluates constraints:
- Burst recurrence: cover at least two 25-minute intervals (~50 minutes).
- Reconciliation: two 30-minute cycles (60 minutes).
- Samples: target ≥ 5,000 requests; at 240 req/min, ~20.8 minutes.
- Business maturity: 10-minute deadline + 2-minute ingest lag; second batch's final outcomes mature 12 minutes after the batch finishes.

Thus, the team selects a 60-minute window post-`T_effective` to span two reconciliation cycles and more than two expected burst intervals. This choice fits this hypothetical case—not a rule that "every incident waits one hour."

### 9.3. Timeline and Results

Assume `T_effective = 14:20`. Two batches launch at 14:30 and 15:00, each processing 1,000 operations.

| Time | Observation / Action | Outcome |
| --- | --- | --- |
| 14:20 | New rate/concurrency config effective | Start 60-minute window |
| 14:25 | Fast window 1: 1,200 requests | 1,195 on-time (99.58%); p99 480 ms; no hard gate breached |
| 14:30 | Reconciliation cycle 1 starts | Watch workers/dependencies |
| 14:37 | Batch 1 finishes 1,000 operations | Zero duplicates; waiting for outcome maturity |
| 14:40 | Fast/service window 2: 3,600 requests | 3,590 on-time (99.72%); p99 455 ms |
| 14:49 | Batch 1 outcomes mature (10m deadline + 2m lag) | 1,000/1,000 reconciled |
| 15:00 | Reconciliation cycle 2 starts | Watch retries/DB/provider |
| 15:07 | Batch 2 finishes 1,000 operations | Zero duplicates; waiting for outcome maturity |
| 15:19 | Batch 2 outcomes mature | 1,000/1,000 reconciled |
| 15:20 | 60-minute window ends | Covered two batches and sufficient samples |
| 15:25 | IC reviews and confirms | `T_recovered` within hypothetical scope |

Total requests across the window:
- 14:20–14:25: 1,200 requests, 1,195 on-time.
- 14:25–14:40: 3,600 requests, 3,590 on-time.
- 14:40–15:20: 9,600 requests, 9,572 on-time.

Totals:

```text
Total requests = 1,200 + 3,600 + 9,600 = 14,400
On-time = 1,195 + 3,590 + 9,572 = 14,357
On-time SLI = 14,357 / 14,400 * 100 = 99.701%
Late/failed = 14,400 - 14,357 = 43
```

Service window summary:
- On-time SLI 99.70%, clearing the 99.5% training threshold.
- Window-end p99 445 ms, below 500 ms threshold.
- Provider 429s within budget; retry amplification flat.
- Both batches (2,000 total operations) reconciled.
- Zero new duplicate captures; zero severe ledger mismatches.
- Telemetry coverage passed across in-scope regions/cohorts.

The IC confirms recovery at 15:25 after reviewing evidence. Notice that although Batch 2 finished at 15:07, its outcomes matured at 15:19; evaluating at 15:10 would be HOLD—never count PENDING operations as successes.

### 9.4. What If a Signal Fails?

- If p99 spikes at minute 45 while SLI holds, the IC inspects cohorts/routes, queues, and dependencies; HOLD/EXTEND if the trend signals an underlying cause.
- If Batch 2 has not yet run, 60 minutes did not cover the required condition; EXTEND or conditionally hand off per policy.
- If a duplicate capture occurs, STOP immediately and open a data/payment safety track without waiting out 60 minutes.
- If telemetry drops in the last 10 minutes, never count that period as PASS; restore telemetry or use an approved independent audit source.
- If real traffic hits only 500 requests instead of 14,400, sample requirements failed; gather representative traffic, safe replay checks, or note conclusion limits.

### 9.5. Phased Communications

**Effective change applied, currently observing:**

> Load-reduction configurations have taken effect. Fast indicators remain within thresholds; the team continues observing across scheduled reconciliation cycles and awaiting mature payment outcomes before confirming recovery.

**When extending:**

> Live transactions currently meet observation thresholds, while the second scheduled reconciliation cycle has not yet completed/reconciled. The team is holding monitoring status and will update once final outcomes mature; safety signals remain under continuous watch.

**When confirming recovery and handing off:**

> Recovery criteria within the declared scope passed across two reconciliation cycles and a representative traffic window. The service is confirmed recovered; operations continues enhanced monitoring for handed-off residuals with explicit owners and reopen thresholds.

## 10. Thresholds and Decisions During Observation Windows

### 10.1. Never Rely on Instantaneous Values Alone

Metrics naturally fluctuate. Combine:
- Hard thresholds for safety conditions.
- Rolling windows for SLIs/latency.
- Consecutive windows when proving stability.
- Trends/slopes to catch gradual degradation.
- Cohort/time-matched baselines.
- Error budget burn rates on matched windows.
- Event counts and sample maturity.

Do not apply one threshold style to every signal. Duplicate payments stop immediately; a brief 1-minute p99 uptick calls for checking samples and cohorts.

### 10.2. Consecutive Windows and Hysteresis

Triggering an alert at 500 ms and clearing at 499 ms causes flapping. Prevent flapping with:
- Separate enter/exit thresholds.
- Minimum durations above/below thresholds.
- Consecutive windows.
- Post-change cooldowns.
- Explicit reset conditions.

Training example: STOP if p99 > 800 ms across two 5-minute windows or > 1,500 ms at any time. PASS if p99 < 500 ms across three consecutive windows with mature business gates. Real thresholds must come from live SLOs and capacity data.

### 10.3. Distinguish "Zero Errors" from "Zero Opportunity to Fail"

If traffic is zero, provider calls did not fire, or batches have not run, zero observed errors prove nothing. Record:
- Event volume.
- Request/job counts per cohort.
- Mature operation counts.
- Count of periodic events actually executed.
- Whether the trigger condition actually occurred.

Where triggers never occurred, conclude "no regressions observed in the witnessed workload"—not "batch cycle verified."

### 10.4. Base Exit Decisions on Evidence

Decision checklist:
1. All fast hard gates PASS?
2. Sufficient samples and cohorts?
3. SLIs/latency meet consecutive window rules?
4. Deadline-bound outcomes matured?
5. Required periodic cycles executed?
6. Dependencies and retry states stable?
7. Telemetry coverage valid?
8. Residuals have owners and escalation paths?
9. Stakeholders received accurate status?

Mark irrelevant items N/A with justification. Where evidence lacks, HOLD/EXTEND or hand off per policy—never force PASS.

## 11. Post-Recovery Monitoring and Handoff

### 11.1. Tiered Post-Confirmation States

Three useful operational states:

| State | Meaning | Owner |
| --- | --- | --- |
| Incident active | Impact ongoing or recovery criteria unmet | IC and incident team |
| Recovered, enhanced monitoring | In-scope SLIs restored; residuals/risks still monitored | Service owner / on-call |
| Normal operations | Enhanced window ended; residuals resolved or accepted per policy | Service owner |

Internal status labels may vary. What matters is preventing ownership gaps between incident response and steady-state operations.

### 11.2. Handoff Package

Must include:
- `T_effective`, `T_observe_start`/`end`, and `T_recovered`.
- Verified scope versus unverified scope.
- Relevant dashboards, alerts, queries, and logs/traces.
- Baselines, samples, denominators, and cohorts.
- Observed batch/dependency cycles.
- Residual jobs, UNKNOWNs, DLQs, or pending reconciliations.
- Owners, backups, deadlines, and ETAs if known.
- Re-escalation thresholds and reopen instructions.
- Unconfirmed hypotheses.

Never toss an unowned alert list across the fence, nor give vague handoffs like "next shift will keep watching."

### 11.3. Re-Escalation Thresholds

Examples:
- On-time SLI drops below 99.5% across two 5-minute windows.
- Provider 429s exceed budget over 5 minutes.
- Oldest queue age rises across 3 consecutive windows.
- Batch reconciliation mismatches > 0 in sensitive scopes.
- One confirmed duplicate payment or wrong-tenant event.
- Telemetry coverage drops in a critical region past allowed duration.

These are training examples; real thresholds match SLOs, business risks, and policy. Hard safety breaches never wait out multiple windows.

## 12. Illustrative Queries and Metrics

Metrics/labels below are examples. Confirm semantics, units, scrape/ingest lag, cardinality, and retention first. Never run heavy queries on degraded production systems.

### 12.1. Request Volume and On-Time Ratio

```promql
sum by (service, region, route) (
  increase(requests_total[15m])
)
```

```promql
sum by (service, region, route) (
  increase(requests_on_time_total[15m])
)
/
clamp_min(
  sum by (service, region, route) (
    increase(requests_total[15m])
  ),
  1
)
```

Both counters need matching cohorts, event semantics, and scopes. When outcomes have maturity lag, numerators must count only deadline-mature cohorts—never divide mature successes by denominators containing brand-new immature requests.

### 12.2. p99 Latency and Error Rate

```promql
histogram_quantile(
  0.99,
  sum by (le, service, route) (
    rate(request_duration_seconds_bucket[10m])
  )
)
```

```promql
sum by (service, route) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
clamp_min(
  sum by (service, route) (
    rate(http_requests_total[5m])
  ),
  1e-6
)
```

Histograms need adequate observations and bucket layouts. Low-volume p99s wobble; inspect observation counts alongside percentiles.

### 12.3. Batch Cycles and Business Maturity

```promql
time() - last_successful_reconciliation_timestamp_seconds
```

Timestamp gauges must record when the reconciled batch succeeded, not when the worker started. Dead exporters freeze series; verify heartbeats and audit ledgers.

### 12.4. Queue Age and Dependency Signals

```promql
max by (queue, job_class) (
  oldest_unresolved_job_age_seconds
)
```

```promql
sum by (dependency, outcome) (
  rate(dependency_requests_total[5m])
)
```

Separate dependency call counts from logical operations; retries raise call rates while business jobs stay flat.

### 12.5. Detecting Missing Telemetry

```promql
absent_over_time(
  requests_total{service="payment-api"}[5m]
)
```

Absence can mean zero traffic or scrape failure. Cross-check target health, synthetic probes, gateway counters, and audit sources before concluding. Never turn no-data into zero.

## 13. Observation Runbook Template

Training YAML only, not production configuration:

```yaml
service: payment-api
purpose: "TRAINING_ONLY"
scope:
  journeys:
    - checkout-payment
  regions:
    - region-a
    - region-b
  cohorts:
    - standard-payment
    - high-value-payment
timing:
  t_apply: "recorded"
  t_effective: "verified on actual traffic"
  observe_start: "at or after effective propagation"
  planned_window: "derived from recurrence, sample, latency and batch cadence"
signals:
  fast:
    - http_5xx
    - p99_latency
    - provider_429
    - db_pool_wait
  service:
    - on_time_success
    - retry_amplification
    - oldest_queue_age
  business:
    - payment_final_status
    - order_state_reconciliation
    - duplicate_capture
maturity:
  business_deadline: "service-defined"
  ingest_lag: "measured"
  batch_cycles_required: "incident-specific"
decision:
  pass: "all scoped gates mature and within thresholds"
  hold: "sample, cohort, telemetry or outcome is pending"
  extend: "a named recurrence/cycle remains unobserved"
  stop: "hard safety or user-impact threshold breached"
  rollback: "approved safe action with effective-state verification"
handoff:
  owner: "named service on-call"
  backup: "named backup"
  residuals: "listed with deadline"
  re_escalation: "explicit threshold and contact path"
audit:
  window_start_end: "recorded"
  sample_and_denominator: "recorded"
  evidence_links: "recorded"
  decisions_and_owners: "recorded"
```

### 13.1. Window Log Template

```text
Incident / service / scope:
Hypothesis and recurrence mechanism:
T_apply / T_effective / T_observe_start:
Planned window / reason for duration:
Fast signals / service signals / business signals:
Baseline / cohort / sample / denominator:
Business deadline / ingest lag / outcome maturity:
Periodic tasks / cycles observed:
Hard gates / pass criteria / extension criteria:
Telemetry coverage / missing or invalid sources:
Window result: PASS / FAIL / PENDING / MISSING / INVALID:
Decision: ADVANCE / HOLD / EXTEND / STOP / ROLLBACK:
IC / signal owner / business owner / scribe:
T_observe_end / T_recovered / T_handoff:
Residual / owner / deadline / re-escalation:
```

## 14. Communication During Observation Windows

### 14.1. Inside an Active Observation Window

> Mitigation is effective within the current scope. Fast signals are within thresholds; the team continues verifying business outcomes and relevant processing cycles prior to confirming recovery. We will update once outcomes mature.

### 14.2. Extending for an Unobserved Cycle

> Service metrics currently meet criteria, yet the relevant periodic cycle has not completed/reconciled. The team is extending observation to verify this condition; safety thresholds remain under continuous watch.

### 14.3. Missing Telemetry

> A critical measurement source is not currently delivering sufficient data to confirm results. The team is inspecting observability pipelines and cross-checking independent sources; recovery status for this signal scope remains pending verification.

### 14.4. Confirming Recovery and Handing Off

> Recovery criteria within the stated scope have passed across the required observation windows and cycles. The incident is confirmed recovered; remaining enhanced monitoring has been handed off to operations owners with explicit reopen thresholds and deadlines.

Updates must specify scope and residuals. Never say "whole system stable" when only one region or route was verified.

## 15. Blameless Postmortems and Improvements

### 15.1. Postmortem Questions

- What burst, scheduled, or load recurrence rate did the failure mechanism follow?
- What data backed the chosen observation window?
- Was `T_effective` verified, or did the team start counting from `T_apply`?
- Were samples/denominators adequate and properly segmented?
- Did business outcomes mature before decisions?
- Were relevant batches, quota resets, token refreshes, or peaks observed?
- Was any no-data/stale telemetry misread as zero?
- Did aggregate metrics mask a failing region/tenant/route?
- Were any hard safety signals delayed waiting for a statistical window?
- Did EXTEND decisions name concrete hypotheses and review times?
- Did handoffs assign owners, backups, alerts, and re-escalation thresholds?
- Did the incident team stay paged unnecessarily when residuals belonged under enhanced monitoring?

Never write "the team didn't watch long enough" as the sole conclusion. Investigate missing recurrence models, business maturity lags, periodic job inventories, telemetry coverage gaps, or absent handoff owners.

### 15.2. Verifiable Improvement Actions

| Finding | Improvement | Verification Method |
| --- | --- | --- |
| Fixed window missed bursts | Document recurrence intervals and window rationale in runbooks | Bursty fault-injection game day |
| Batch hadn't run at IC closure | Catalog periodic jobs and add cycle exit gates | Simulate delayed batch run |
| Pending outcomes counted PASS | Instrument maturity states and deadline/ingest lags | Test cohort with late-arriving events |
| Sample too small | Document per-SLI denominators/sample floors | Load test low-volume and peak traffic |
| Aggregate masked broken cohort | Segment dashboards by region/route/tier | Inject fault into one region |
| No-data treated as zero | Alert on telemetry heartbeats/coverage | Controlled exporter outage drill |
| Unclear `T_effective` | Instrument propagation and actual live traffic versions | Staged rollout verifying per-region convergence |
| Unowned handoff | Template requiring owner/backup/re-escalation | Shift-handoff tabletop |
| Infinite window extensions | Require hypothesis, exit criteria, and review time | Game day forcing EXTEND decision |
| Hard safety waited out window | Separate hard stops from statistical gates | Inject duplicate/data mismatch |

### 15.3. Observation Window Sizing Game Day

In staging/sandbox or an approved scope:

1. Create continuous errors on one route and 20-minute burst errors on another.
2. Add a 30-minute batch plus webhooks with deadlines and ingest lag.
3. Restore config while delaying propagation in one region.
4. Require the team to record region-specific `T_effective`.
5. Drop traffic low enough to create insufficient samples and noisy p99s.
6. Kill an exporter for 5 minutes to test MISSING/no-data handling.
7. Deliver batch outcomes late past deadline.
8. Require the IC to compute `W_signal`, `W_sample`, `W_latency`, and `W_periodic`.
9. Inject a duplicate/data safety event to verify immediate hard stops without waiting out windows.
10. Require HOLD/EXTEND with rationale, owners, and review checkpoints.
11. Conclude with residual handoff, re-escalation rules, and blameless postmortem.

Never inject faults or generate load affecting production without explicit authorization, scope, stop conditions, and approved rollback.

## 16. On-Call Checklist

- [ ] Scope clearly defines service/region/route/tenant/job class.
- [ ] Recurrence hypothesis and failure mechanism written explicitly.
- [ ] `T_apply` and `T_effective` separated; propagation verified.
- [ ] `T_observe_start` does not precede actual in-scope effectiveness.
- [ ] Window rationale covers recurrence, samples, latency, batches, dependencies, and business cycles.
- [ ] Fast, service, business, and safety signals layered cleanly.
- [ ] Baselines match hour, day, route, region, and traffic mix.
- [ ] Denominators, sample sizes, cohorts, and maturity lag recorded.
- [ ] PENDING/MISSING/INVALID never marked PASS.
- [ ] Required periodic tasks executed enough cycles or handed off explicitly.
- [ ] Hard safety gates stop immediately without waiting out observation windows.
- [ ] EXTEND records unverified hypothesis, duration, and review timestamp.
- [ ] Dashboards/alerts and telemetry coverage verified.
- [ ] Owner, observer, IC, and scribe assigned.
- [ ] `T_observe_end`, `T_recovered`, and `T_handoff` logged separately.
- [ ] Residuals, owners, backups, deadlines, and re-escalation thresholds clear.
- [ ] Stakeholder updates distinguish recovered service from enhanced monitoring.

## 17. Self-Check Exercises and Suggested Answers

**Exercise 1 – Bursty faults.** Faults recur roughly every 20–25 minutes. Does 5 green minutes confirm recovery?

**Hint:** No. The window missed the recurrence interval. Observe across relevant intervals or test recurrence safely; note explicitly if the trigger workload never appeared.

**Exercise 2 – 30-minute batch.** Incident involves a batch running every 30 minutes. Is a 10-minute post-mitigation window enough?

**Hint:** It does not verify the batch path. Cover the actual batch run and outcome maturity; two cycles may be warranted depending on risk and history.

**Exercise 3 – `T_apply` vs. `T_effective`.** Routing command runs at 10:00, propagation finishes at 10:04. When does observation start?

**Hint:** At 10:04 within converged scope, or tracked per cohort/region where propagation varies.

**Exercise 4 – Business maturity.** Deadline 5 minutes, ingest lag 2 minutes. Roughly when does a cohort ending at 10:00 mature?

**Hint:** Around 10:07 under these assumptions. Before then, keep cohort PENDING.

**Exercise 5 – Sample size.** Traffic is 240 requests/min; need 5,000 requests. Minimum wait at steady rate?

**Hint:** 5,000 / 240 = 20.83 minutes (~20 minutes 50 seconds). With uneven traffic, monitor actual denominators.

**Exercise 6 – Case SLI math.** 14,357 on-time out of 14,400 requests. Rate?

**Hint:** 14,357 / 14,400 × 100 ≈ **99.70%**.

**Exercise 7 – Rare faults.** Event averages 1 per 20 minutes under an independent Poisson model. Roughly what probability of seeing ≥ 1 event in 60 minutes?

**Hint:** `lambda = 0.05/min`; `P(at least one) = 1 - exp(-3) ≈` **95.0%**. This is a hypothetical model, not a guarantee.

**Exercise 8 – No traffic.** Error rate is 0 while request count is also 0. Can it PASS?

**Hint:** No. Zero opportunity to observe failures; gate is MISSING/INSUFFICIENT_SAMPLE, not PASS.

**Exercise 9 – p99 on 100 samples.** Should you trust p99 from 100 requests?

**Hint:** Be very cautious; the 1% tail holds roughly one observation. Inspect counts, histograms, longer windows, and cohorts.

**Exercise 10 – Aggregate hides region.** Global SLI is 99.9%, yet one region fails 100%. What should you inspect?

**Hint:** Segment by region/route/cohort and traffic share. Aggregates must never mask severe cohort impact.

**Exercise 11 – Pending outcomes.** Dashboard reports 99.8% success while 20% of requests have not reached their deadline. Can you close the gate?

**Hint:** No. Evaluate mature cohorts only, or HOLD until deadline + ingest lag finish.

**Exercise 12 – Provider quota reset.** Errors appear only after hourly quota resets. Is a 15-minute window enough?

**Hint:** It misses the quota reset cycle. Watch across the reset or run safe tests in an appropriate environment.

**Exercise 13 – Hard safety.** In minute 3 of the window, a duplicate payment surfaces. Wait out the 30-minute window?

**Hint:** No. Hard stop immediately, preserve evidence, investigate, and run payment/data safety protocols.

**Exercise 14 – Lost telemetry.** Exporter dies for the last 10 minutes with zero service error alerts. Does the window PASS?

**Hint:** Not for the missing signals. Status is MISSING; restore telemetry or use an approved independent source.

**Exercise 15 – Extending.** Batch 2 hasn't run yet while all fast metrics are green. What should the IC do?

**Hint:** HOLD/EXTEND if the batch is an unverified hypothesis—logging run time, owner, and review time—or hand off with clear residuals if policy permits.

**Exercise 16 – Traffic mix.** SLI rises because admission control rejects 40% of heavy requests. Can recovery be declared?

**Hint:** No. Measure rejected/deferred demand and user journeys; success rates over admitted traffic alone mislead.

**Exercise 17 – Cache TTL.** Incident stems from cache refreshes every 45 minutes. Is 10 minutes enough?

**Hint:** It misses the refresh. Verify at least the refresh cycle, run controlled checks, or hand off if waiting is impractical.

**Exercise 18 – Batch maturity.** Batch finishes at 15:07 with a 10-minute deadline and 2-minute ingest lag. When do outcomes mature?

**Hint:** Around 15:19 under those assumptions. Earlier results remain PENDING.

**Exercise 19 – Two cohorts.** Region A has sufficient samples while Region B has zero traffic. Can the entire service be confirmed?

**Hint:** Confirm only Region A scope. Region B stays unverified; gather controlled synthetic evidence or note clearly in handoff.

**Exercise 20 – Infinite extensions.** Every review adds "30 more minutes to be sure" without any new hypothesis. What is wrong?

**Hint:** Lacks clear exit criteria and decision ownership. State exact unverified risks and upcoming evidence, or transition to enhanced monitoring.

**Exercise 21 – Burn rate.** 5-minute error rate spikes while the 1-hour rate still passes. Can it be ignored?

**Hint:** Not automatically. Check hard thresholds, impact, trends, and multi-window burn rates; fast spikes warn early while long windows lag.

**Exercise 22 – `T_recovered`.** Batch ran, yet outcomes remain unreconciled. Can `T_recovered` be logged?

**Hint:** Not if batch outcome is an exit gate. You can log service behavior restored while business confirmation stays pending; hand off only if policy allows with clear owners.

**Exercise 23 – Handoff.** Name four items transferred to on-call when the IC closes an incident.

**Hint:** Dashboards/alerts; residuals with owners/deadlines; re-escalation thresholds; verified vs. unverified scope and ongoing cycles to watch—alongside `T_effective`/`T_recovered`.

**Exercise 24 – Writing an update.** Draft a status line when fast signals are green while awaiting the second reconciliation batch.

**Hint:** "Service metrics currently meet criteria; the team is awaiting reconciliation results from the second cycle before confirming recovery in this business scope. Safety thresholds remain under continuous watch."

---

**Key Takeaway:** **Monitoring over windows matched to incident characteristics** means testing a concrete hypothesis across the right signals, samples, lags, and cycles. Start from `T_effective`; separate fast signals from PENDING business outcomes; cover recurrence, samples, batches, and dependency cadences; treat MISSING/INVALID as insufficient evidence. Hard safety gates always halt immediately. The IC confirms recovery only within proven scope, handing off residuals with explicit owners, deadlines, alerts, and reopen triggers.
