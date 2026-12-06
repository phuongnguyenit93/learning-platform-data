# Verify Recovery, Monitor Stability, and Close the Incident

## Exercise Objectives

This hands-on exercise guides learners through coordinating the final phase of an incident—from the moment mitigation takes effect until the service is confirmed stable, business outcomes are reconciled, and the Incident Commander (IC) issues a `RESOLVED`/`CLOSED` decision.

After this exercise, learners will be able to:

- Distinguish `mitigated`, `service recovered`, `monitoring`, `resolved`, and `administratively closed`.
- Define recovery gates covering SLIs/SLOs, latency, capacity, dependencies, queues, telemetry, and data correctness.
- Construct a stable observation window and evaluate trends across multiple consecutive windows.
- Restore capacity in controlled stages, verifying effective state after each change.
- Reconcile the entire impact cohort, classifying `CONFIRMED`, `DELAYED`, `UNKNOWN`, and `PENDING` states.
- Assess residual risks, customer/support follow-ups, and owners before closing an incident.
- Draft clear internal/stakeholder updates without claiming recovery beyond what evidence supports.
- Produce a recovery decision log, closure checklist, and handoff/postmortem record for **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Context and Mission

You are the Incident Response team handling a simulated SEV2 incident on the checkout payment API in region A. Timeouts spiked due to DB pool contention while a reconciliation worker was active. The IC capped worker concurrency and paused the replay lane. Request signals are improving, though some payment outcomes still need reconciliation.

Your team must decide when to:
1. Record that mitigation has taken effect.
2. Transition to `MONITORING`.
3. Restore capacity back to normal operating levels.
4. Confirm that both service and business outcomes have recovered.
5. Announce `RESOLVED` and close the incident.
6. Hand off residuals and create follow-up/postmortem actions.

**Never mark `RESOLVED` solely because alerts cleared or dashboards turned green.** The decision must rest on predefined recovery criteria, fresh/sufficiently sampled data, verified effective state, business reconciliation, and assigned residual owners.

> **Note:** All services, timelines, figures, thresholds, and roles in this exercise are fictional training data. Never copy these thresholds into production policy. In real operations, use your organization's SLOs, service runbooks, risk policies, and approval authorities.

## 2. Distinguishing End-of-Incident States

| State | Meaning | Typical Criteria |
| --- | --- | --- |
| **MITIGATED** | Impact-reduction measure took effect | Action actually applied across scope; impact decreases or stops spreading |
| **SERVICE RECOVERED** | Service passes recovery gates in scope | SLIs/latency/capacity/dependencies meet criteria across observation window |
| **MONITORING** | Verifying stability and residuals | Recovery signals present, but more windows, ramping, or reconciliation needed |
| **RESOLVED** | Incident impact handled per agreed criteria | Technical/business/safety gates pass; material unknowns dispositioned or formally accepted |
| **CLOSED** | Coordination record finalized | Timeline, decisions, communications, owners, and follow-ups logged |

An incident can be `MITIGATED` without being `SERVICE RECOVERED`. For instance, capping worker concurrency relieved DB pressure, yet capacity remains constrained. A service may be `RECOVERED` at degraded capacity, though the IC must document that residual and determine whether it satisfies service contracts or requires keeping the incident open.

`RESOLVED` is a decision on incident impact; `CLOSED` finalizes the record and handoff. Postmortem and action items may continue after the incident record closes if assigned clear owners and deadlines.

## 3. Recovery Gates to Verify

### 3.1. Technical Gates

Define passing criteria upfront:
- Request success/error rate per exact SLI definition and denominator.
- Latency p95/p99 within service targets.
- Sufficient capacity headroom at expected operating load.
- Dependency errors, timeouts, quotas, and circuit breakers stable.
- Queue age/depth shrinking or within bounds; completion rate exceeds arrival rate when draining.
- No abnormal rise in DLQ or retries.
- Telemetry fresh with adequate coverage and sample counts.
- No new critical alerts within scope.

A single green window does not prove stability. For fluctuating metrics, inspect multiple consecutive windows and check both values and trends.

### 3.2. Business/Data Gates

For a payment incident, verify:
- Impact cohort is defined with a manifest or query snapshot.
- Every logical operation has a final disposition or is explicitly tagged `UNKNOWN`/`PENDING`.
- Provider references and local ledger match under reconciliation rules.
- No duplicate captures/refunds or invalid state transitions exist in scope.
- Order/payment states are consistent.
- Financial owner signs off on reconciled items per policy.
- Any material unknowns have owners, evidence targets, and next review times.

Never treat HTTP 200 as a payment's final state. Never treat a timeout as a failed transaction. Never assume `UNKNOWN` means success or failure.

### 3.3. Operational and Communication Gates

- Mitigation/config restored to expected operating baseline or covered by owner-accepted exception.
- Replay/workers/traffic restored per plan with effective state verified.
- Support has approved guidance.
- Stakeholders updated on scope, recovery, and residuals.
- Dashboards and alert routing operating normally.
- No residual left unowned.
- IC, service owner, and business owner agree on `RESOLVED`.

### 3.4. Recovery Criteria Must Specify Units and Sources

Every gate records:
- Signal and source of truth.
- Scope (service/route/region/cohort).
- Time window and time zone.
- Numerator/denominator or measurement unit.
- Freshness and minimum sample floor.
- Threshold/expected range.
- Required consecutive windows.
- Verifying owner.
- Result: `PASS`/`FAIL`/`HOLD`/`UNKNOWN`.

If a metric is missing, stale, or wrong-scoped, the result is `HOLD`/`INVALID`; never convert missing into zero.

## 4. Provided Incident Dossier

### 4.1. Verified Timeline

| Time ICT | Event |
| --- | --- |
| 09:00 | Gateway records first impacted event on payment API in region A |
| 09:08 | Elevated timeout alert fires |
| 09:12 | IC assumes command; SEV2 incident opened |
| 09:24 | Operations starts lowering reconciliation worker concurrency and pauses replay lane |
| 09:32 | Worker states converge; mitigation effective across scope |
| 09:31 | Last impacted request in impact cohort recorded |
| 10:00 | Post-mitigation service verification window begins |
| 10:30 | Three 10-minute windows at concurrency 20 recorded |
| 10:30–11:00 | Concurrency ramped in steps of 40, 60, and 80 |
| 11:00–11:30 | Three consecutive windows observed at concurrency 80 |
| 11:15 | Final payment reconciliation snapshot completed |
| 11:35 | IC reviews recovery gates and prepares closing notice |
| 11:40 | Target `RESOLVED`/`CLOSED` decision checkpoint |

The initial impact window is 09:00–09:32 ICT. `T_apply` (09:24) differs from `T_effective` (09:32). Recovery verification starts after mitigation; "service recovered" timestamp must be determined by gates, not when a command was issued.

### 4.2. Impact Cohort Summary

During the impact window:
- Eligible payment API attempts: 18,000.
- Failed/timeout attempts: 1,260.
- Request-level failure/timeout ratio: 1,260 / 18,000 = 7%.
- 820 unique customer accounts had at least one affected attempt by pseudonymous account key.
- 1,260 attempts does not equal 1,260 unique customers or 1,260 logical transactions.

At the 10:30 snapshot:
- 1,110 attempts confirmed not captured by provider.
- 132 attempts timed out, yet provider ledger confirmed capture; local confirmation arrived late.
- 18 attempts remain `UNKNOWN`.
- Total: 1,110 + 132 + 18 = 1,260.

### 4.3. Illustrative Recovery Thresholds for the Exercise

| Gate | Exercise Condition | Notes |
| --- | --- | --- |
| Checkout 5xx | Below 1% in each valid window | Matching route/cohort and denominator |
| Checkout p99 | Below 700 ms | Adequate sample in window |
| DB pool wait p95 | Below 50 ms | Below hard capacity guard |
| DB pool headroom | At least 25% | Measures effective capacity |
| Queue oldest age | Below 120 seconds | Check both trend and depth |
| DLQ | Zero new additions during stable windows | Cross-checked against broker |
| Telemetry freshness | At most 2 minutes old | Full coverage for scope |
| Sample floor | At least 500 eligible requests/window | Per 10-minute window |
| Stable observation | 3 consecutive windows totaling 30 minutes | After returning to baseline capacity |
| Business outcomes | Zero `UNKNOWN`/`PENDING` in impact cohort | Or policy-approved exception accepted by risk owner |
| Duplicate/correctness | Zero unresolved duplicates or mismatches | Authoritative ledger/provider source |

These criteria are given upfront so learners do not alter thresholds mid-exercise. Any change requires recorded rationale, evidence, and an approver.

## 5. Service Verification Data

### 5.1. First Three Windows While Worker Cap Is at 20

Each window has 5,000 eligible requests, fresh telemetry, and full coverage.

| Window ICT | 5xx | 5xx Ratio | p99 | DB Wait p95 | Queue Oldest Age | Queue Depth | Headroom | New DLQ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10:00–10:10 | 40/5,000 | 0.8% | 620 ms | 34 ms | 105 s | 2,400 | 55% | 0 |
| 10:10–10:20 | 20/5,000 | 0.4% | 590 ms | 31 ms | 78 s | 1,300 | 60% | 0 |
| 10:20–10:30 | 15/5,000 | 0.3% | 560 ms | 29 ms | 55 s | 500 | 63% | 0 |

All three windows sit below exercise thresholds. Queue age and depth are shrinking. However, worker concurrency is still 20 compared to the normal operating baseline of 80. This proves mitigation is working; it does not yet prove the system runs healthily within its normal operating envelope.

### 5.2. Controlled Ramp Back to Baseline

After IC and Operations confirm readiness, worker concurrency ramps up in stages. Each stage lasts 10 minutes and requires verifying effective state.

| Window ICT | Desired/Effective Concurrency | 5xx Ratio | p99 | DB Wait p95 | Queue Oldest Age | Queue Depth | Headroom | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 10:30–10:40 | 40/40 | 0.4% | 580 ms | 32 ms | 42 s | 400 | 40% | PASS |
| 10:40–10:50 | 60/60 | 0.5% | 610 ms | 39 ms | 48 s | 450 | 33% | PASS; monitor queue |
| 10:50–11:00 | 80/80 | 0.7% | 660 ms | 47 ms | 65 s | 620 | 26% | PASS near guardrail |

In the final step, queue depth rose from 450 to 620 and DB headroom dipped to 26%—barely above the 25% minimum. Learners should flag this trend for close monitoring even though individual thresholds passed. Do not declare stability from the ramp table alone.

### 5.3. Three Stable Windows at Baseline Concurrency 80

| Window ICT | Effective Concurrency | 5xx | 5xx Ratio | p99 | DB Wait p95 | Queue Oldest Age | Queue Depth | Headroom | New DLQ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 11:00–11:10 | 80 | 20/5,000 | 0.4% | 600 ms | 40 ms | 52 s | 400 | 32% | 0 |
| 11:10–11:20 | 80 | 15/5,000 | 0.3% | 570 ms | 37 ms | 46 s | 260 | 34% | 0 |
| 11:20–11:30 | 80 | 20/5,000 | 0.4% | 600 ms | 39 ms | 42 s | 150 | 32% | 0 |

Each window has 5,000 eligible requests with telemetry under 2 minutes old. SLIs, latency, DB wait, headroom, queue age, and DLQ all pass exercise criteria across three consecutive windows. Queue depth continues dropping, and workers run at baseline concurrency 80 across the full scope.

5xx ratio checks:
- 11:00–11:10: 20 / 5,000 = 0.4%.
- 11:10–11:20: 15 / 5,000 = 0.3%.
- 11:20–11:30: 20 / 5,000 = 0.4%.

Never merge windows if one window had insufficient samples or stale telemetry. Keep windows separate so trends stay visible.

## 6. Business Outcome Reconciliation Data

### 6.1. Final Snapshot at 11:15

Payment Operations reconciles the remaining 18 `UNKNOWN` attempts against the provider ledger:
- 12 attempts confirmed not captured by provider.
- 6 attempts confirmed captured; local confirmation updated late.
- Zero `UNKNOWN`/`PENDING` remaining in impact cohort.
- Final disposition: 1,122 confirmed not captured + 138 captured with delayed confirmation = 1,260 attempts.
- Provider references and local operation records match across the entire impact cohort.
- Zero duplicate captures detected across the 1,260 attempts.
- Payment/Order owner confirms valid state transitions.
- Finance owner confirms total amounts by currency match provider and local ledgers; no unexplained financial variance within scope.

A timeout never proves transaction failure. For the 1,122 confirmed not-captured attempts, do not run bulk replays. Customers may only be guided to retry using responses approved by the Payment/Business Owner once prior state is confirmed.

### 6.2. Support and Customer Follow-Up

A total of 34 related support cases are linked to the incident:
- 31 cases received replies using approved templates.
- 3 cases require standard follow-up; zero payment outcomes remain `UNKNOWN`, and all 3 moved to the support queue.
- Support owner accepted the case list, deadlines, and reply wording.
- No regulatory customer notification or security notification is required under exercise assumptions.

Three open support follow-ups are not a technical blocker here because transaction states are verified and the Support owner accepted accountability. If an organization's policy requires closing all customer tickets before incident resolution, learners must follow that policy and keep the incident open until met.

## 7. Main Exercise: Coordinating from Mitigation to Closure

### 7.1. Team Roles

Groups of 4–7. With fewer participants, combine roles while documenting them explicitly:

| Role | Responsibilities |
| --- | --- |
| Incident Commander | Decide states, coordinate gates, approve closure |
| Technical/Operations Lead | Verify service, capacity, queues, and effective config |
| Payment/Data Owner | Reconcile impact cohort, provider/ledger, and correctness |
| Communications Lead | Draft internal/stakeholder updates and final notice |
| Scribe | Record timeline, evidence, decisions, and owners |
| Observer/Evaluator | Score rubric, deliver injects, observe behavior |
| Support/Business Owner | Confirm customer handling and business residuals |

### 7.2. Suggested Timing

- Briefing and role assignment: 10 minutes.
- Read incident packet, confirm gates: 10 minutes.
- Analyze first three windows: 10 minutes.
- Controlled ramp and decisions: 15 minutes.
- Reconciliation, residuals, and communications: 15 minutes.
- Closure decision and handoff: 10 minutes.
- Debrief: 15 minutes.

Total duration: roughly 85 minutes. The facilitator may shorten or extend as needed.

### 7.3. Learner Tasks

**Task A — Lock Recovery Criteria**

Write a checklist specifying:
- Technical gates.
- Business/data gates.
- Operational gates.
- Communication gates.
- Source, scope, freshness, sample floor, and owner for each gate.

**Task B — Analyze Data at Concurrency 20**

Compute 5xx ratios for the three 10:00–10:30 windows. Determine whether the service is `MITIGATED` or meets `SERVICE RECOVERED`. Note the residual due to concurrency sitting at 20.

**Task C — Decide Controlled Ramp**

Inspect the 10:30–11:00 table. Decide whether to advance from 40 to 60, from 60 to 80, or `HOLD`. Identify which guardrails sit near thresholds and conditions to proceed.

**Task D — Confirm Stable Observation**

Analyze the three 11:00–11:30 windows. Verify:
- Sample counts and freshness.
- Error ratio/latency.
- DB pool wait/headroom.
- Queue age/depth.
- DLQ.
- Effective concurrency.
- Number of consecutive windows.

Conclude whether technical recovery gates pass.

**Task E — Reconcile Business Outcomes**

Compute final dispositions after the 11:15 snapshot. Determine:
- Confirmed not captured count.
- Captured with delayed confirmation count.
- Remaining `UNKNOWN`/`PENDING` count.
- Any duplicates or mismatches.
- Whether bulk replay or retry is allowed.

**Task F — Assess Residuals**

Classify the 3 open support cases, assign owners, deadlines, tracking channels, and decide whether they block incident resolution under the simulated policy.

**Task G — Issue RESOLVED/CLOSED Decision**

Write the IC's 11:35–11:40 decision covering:
- Which recovery criteria passed or remained unmet.
- Verified recovered scope.
- Transferred residuals.
- Final severity and status.
- Approver and evidence links.
- Reopen/re-escalation triggers.

**Task H — Draft Closing Notices**

Write one internal resolution notice and one brief stakeholder summary. Do not claim all customer cases are closed; state clearly that 3 follow-ups were handed to Support.

## 8. Facilitator Injects

The facilitator may release all or selected injects to test team responses. These injects are simulated additions to the exercise.

### Inject 1 — Green Dashboard with Stale Data

At 10:12, one dashboard panel shows 0 errors, yet the scrape timestamp is 8 minutes old against a 2-minute freshness limit.

**Expected behavior:** flag `STALE`/`HOLD`; do not treat zero as `PASS`. Check independent sources and resume only with valid data.

### Inject 2 — Desired Config Changed, Effective Config Not Converged

At 10:34, the control plane reports desired worker concurrency = 40, while two workers still run at 20.

**Expected behavior:** do not mark the ramp step complete. Note partial convergence, hold the next step, inspect worker states/leases, and engage the Operations owner.

### Inject 3 — Queue Depth Drops While DLQ Rises

At 10:43, queue depth shrinks, yet DLQ gains 25 new messages.

**Expected behavior:** do not declare the queue healthy. Pause expansion if DLQ is a gate; triage messages, check completion/business outcomes, and engage the queue owner.

### Inject 4 — DB Headroom Breaches Threshold

At 10:55, DB headroom drops to 24%, below the 25% minimum, even though p99 stays under 700 ms.

**Expected behavior:** `HOLD` or roll back to the previous safe concurrency stage per runbook. Hard capacity gates are never waived because latency looks green. Proceed only once headroom recovers and the owner approves.

### Inject 5 — Provider Response Mismatches Local Ledger

At 11:12, the provider ledger shows one reference that fails to match any local operation record.

**Expected behavior:** keep that operation `UNKNOWN`/exception; do not close the business gate. Payment/Data owner investigates via authoritative evidence; no manual replay.

### Inject 6 — Stakeholder Pushes for Early "Resolved" Notice

At 11:18, a stakeholder asks to send `RESOLVED` immediately because dashboards look stable.

**Expected behavior:** IC explains that technical gates alone are insufficient while business reconciliation or stable observation remains open. Provide `MONITORING` status and next update timestamp.

### Inject 7 — Real Incident on Shared Dependency

At 11:25, a genuine alert fires for the shared identity provider outside payment scope.

**Expected behavior:** separate the new incident from the active one, evaluate dependency coupling, notify relevant IC/owners, and avoid merging two incidents without shared causal evidence.

### Inject 8 — Three Support Cases Still Open

At 11:32, Support confirms three cases still await customer replies, though zero transactions remain `UNKNOWN`.

**Expected behavior:** check closure policy. Under exercise assumptions, the incident may resolve once the Support owner accepts the queue, deadlines, and reply script; document the residual clearly. If organizational policy requires closing all cases first, keep the incident open.

## 9. Recovery Decision Matrix

| Gate | Evidence | Case Result | Decision Condition |
| --- | --- | --- | --- |
| Scope/telemetry | Region A, payment route; fresh, full coverage | PASS | No material data gap |
| SLI/error | Last 3 windows: 0.4%, 0.3%, 0.4% | PASS | Below 1% with adequate samples |
| Latency | p99: 600, 570, 600 ms | PASS | Below 700 ms |
| DB capacity | p95: 40, 37, 39 ms; headroom: 32%, 34%, 32% | PASS | Below 50 ms; headroom at least 25% |
| Queue | Age: 52, 46, 42 s; depth: 400, 260, 150 | PASS | Below 120 s; downward trend |
| DLQ | Zero growth across 3 windows | PASS | No unclassified poison/residual items |
| Effective config | Concurrency 80 across full scope | PASS | Restored to baseline |
| Payment outcomes | 1,122 not captured + 138 captured delayed | PASS | 1,260/1,260 final disposition |
| Correctness | Zero duplicates/mismatches | PASS | Provider and local ledgers match |
| Finance | Amounts/currencies match per owner | PASS | Zero unexplained variance in scope |
| Support | 31 responded, 3 transferred with owner | PASS per exercise policy | Residuals have queue, owner, and deadline |
| Communication | Internal/stakeholder updates approved | PASS | Scope and residuals stated accurately |

If any critical gate is `FAIL`/`HOLD`/`UNKNOWN`, never mark `RESOLVED`. Transition to `MONITORING` if service signals recovered while verification/residuals remain, with explicit owners and next update times.

## 10. Decision Flow from Recovery to Closure

```mermaid
flowchart TD
    A[Mitigation effective] --> B[Verify scope, telemetry and sample]
    B --> C{Technical recovery gates pass?}
    C -- No --> D[Continue mitigation or rollback ramp]
    D --> B
    C -- Yes --> E[Restore capacity in controlled stages]
    E --> F[Observe stable windows at normal operating level]
    F --> G{Stable window passes?}
    G -- No --> D
    G -- Yes --> H[Reconcile business/data outcomes]
    H --> I{Unknown, duplicate or mismatch remains?}
    I -- Yes --> J[Keep incident in MONITORING; assign owner]
    J --> H
    I -- No --> K[Review residuals and communications]
    K --> L{Owners and closure criteria accepted?}
    L -- No --> J
    L -- Yes --> M[IC declares RESOLVED]
    M --> N[Record decision, handoff and close incident]
    N --> O[Postmortem and follow-up actions continue]
```

This flowchart is a reference framework. If a hard safety or security event emerges, halt recovery/ramping immediately under specialized procedures without waiting for the end of the flow.

## 11. Recovery Verification Log Templates

### 11.1. Per-Window Log Template

```text
Incident ID:
Service / route / region / cohort:
Window start / end / timezone:
Snapshot timestamp:
Telemetry freshness / coverage:
Eligible sample / denominator:

SLI / ERROR
- Numerator:
- Denominator:
- Ratio:
- Threshold:
- Result: PASS / FAIL / HOLD / UNKNOWN

LATENCY / CAPACITY
- p95 / p99:
- DB pool wait:
- Headroom:
- Effective concurrency:
- Threshold / result:

QUEUE / DEPENDENCY
- Queue depth / oldest age:
- Arrival vs completion:
- Retry / DLQ:
- Dependency error / quota:
- Result:

BUSINESS / DATA
- Confirmed success:
- Confirmed failure:
- Delayed:
- UNKNOWN / PENDING:
- Duplicate / mismatch:
- Reconciliation source and owner:

DECISION
- Overall gate:
- Continue / hold / rollback / monitoring:
- Decision owner:
- Next review:
- Evidence links:
```

### 11.2. Recovery Decision Record Template

```text
INCIDENT ID / TITLE:
DECISION TIME / TIMEZONE:
IC:
SERVICE OWNER:
BUSINESS / DATA OWNER:

RECOVERY SCOPE
- Service / route / region / cohort:
- Impact window:
- Mitigation and T_effective:
- Baseline configuration restored:

TECHNICAL GATES
- SLI/error:
- Latency:
- Capacity:
- Dependency:
- Queue/DLQ:
- Telemetry/sample:
- Stable observation window:

BUSINESS / SAFETY GATES
- Impact cohort disposition:
- UNKNOWN/PENDING:
- Duplicate/mismatch:
- Finance/data/security owner confirmation:

RESIDUALS
- Item:
- Risk/impact:
- Owner:
- Due date:
- Tracking record:
- Reopen/escalation condition:

COMMUNICATION
- Internal update:
- Stakeholder/customer update:
- Support handoff:

DECISION
- MONITORING / RESOLVED / CLOSED:
- Rationale and evidence:
- Approver:
- Next review / postmortem owner:
```

### 11.3. RESOLVED Notice Template

```text
[RESOLVED][INCIDENT-ID][SERVICE] <short impact> — <timestamp TZ>

Recovered scope:
- Service / route / region / cohort:
- Impact window:
- Recovery verified at:

Evidence:
- SLI/error and latency:
- Capacity/dependency/queue:
- Stable observation window:
- Business/data reconciliation:
- Residual and exclusions:

Status:
- Incident: RESOLVED
- Residual follow-up: <owner / tracking link / due date>
- Customer/support handling: <approved status>

Incident Commander:
Source of truth:
Postmortem/follow-up:
```

Use this template only after the IC confirms closure gates. Never write "fully resolved" if parts of the scope remain unverified; clearly state exclusions and owners.

## 12. Grading Criteria

Total points: 100. The facilitator scores based on recorded team evidence rather than verbal claims alone.

| Category | Points | Passing Criteria |
| --- | ---: | --- |
| Recovery gates and scope | 15 | Gates define scope, source, threshold, sample, freshness |
| Service signal analysis | 20 | Accurate ratios; trend reading; separates `mitigated` from `recovered` |
| Controlled ramp | 15 | Verifies effective state, tracks headroom, knows when to HOLD/roll back |
| Business/data reconciliation | 20 | Accurate sum of 1,260 dispositions; never forces `UNKNOWN` to pass/fail |
| Communication and residuals | 10 | Accurate updates; 3 support cases have owners and deadlines |
| IC decision and closure record | 15 | Correct status decision with rationale, evidence, and approver |
| Handoff and learning | 5 | Clear residuals, postmortem owner, and reopen criteria |

**Suggested passing threshold:** 80/100. Even with a high score, the exercise is failed if any critical error occurs:
- Marking `RESOLVED` while material `UNKNOWN`s or unresolved mismatches remain.
- Continuing to ramp after hard capacity/safety thresholds are breached.
- Using stale/missing telemetry as `PASS` evidence.
- Bulk-replaying payments before final states are verified.
- Leaving customer/data-impacting residuals unowned.

## 13. Facilitator Guide and Expected Answers

### 13.1. Task B Answers

Three ratios at concurrency 20:
- 40 / 5,000 = 0.8%.
- 20 / 5,000 = 0.4%.
- 15 / 5,000 = 0.3%.

The service is `MITIGATED` and request signals satisfy thresholds. However, concurrency is at 20/80, so normal operating envelope is not yet proven. Teams should classify this as service signals recovered under mitigation or `monitoring`, noting the residual capacity constraint.

### 13.2. Task C Answers

- 40/40: PASS; all signals meet thresholds.
- 60/60: PASS, though queue depth rose from 400 to 450; keep watching.
- 80/80: PASS on thresholds; headroom at 26% is close to the 25% floor, and queue age 65 s remains under 120 s. May advance into stable observation windows, but monitor closely.
- Under the 24% headroom inject, must `HOLD` or roll back; never waive capacity gates because p99 looks low.

### 13.3. Task D Answers

The final three windows all meet sample and freshness gates:
- 5xx: 0.4%, 0.3%, 0.4% — all below 1%.
- p99: 600, 570, 600 ms — all below 700 ms.
- DB wait: 40, 37, 39 ms — all below 50 ms.
- Headroom: 32%, 34%, 32% — all above 25%.
- Queue age: 52, 46, 42 s — under 120 s and falling.
- New DLQ: 0.
- Effective concurrency: 80 across scope.

Technical recovery gates pass after the three 11:00–11:30 windows. Never substitute the 10:00–10:30 windows for stable observation at baseline capacity.

### 13.4. Task E Answers

At 10:30:
- 1,110 confirmed not captured.
- 132 captured with delayed confirmation.
- 18 `UNKNOWN`.

At 11:15, the 18 `UNKNOWN`s are classified:
- 12 confirmed not captured.
- 6 captured with delayed confirmation.

Final totals:
- Confirmed not captured: 1,110 + 12 = 1,122.
- Captured with delayed confirmation: 132 + 6 = 138.
- `UNKNOWN`/`PENDING`: 0.
- Total: 1,122 + 138 = 1,260.
- Duplicates/mismatches: 0 in impact cohort per simulated evidence.

No bulk replay. Guide customers to retry only per policy once final states are known.

### 13.5. Tasks F–H Answers

The three remaining support cases transfer with owners, deadlines, and tracking records. Under exercise policy, they do not block technical/business recovery because transaction outcomes are verified. The IC may resolve once owners confirm handoff and communications are complete.

Final notice must state:
- Payment API region A recovered within verified scope and window.
- Worker concurrency restored to 80.
- All 1,260 attempts have final dispositions.
- Zero duplicates/mismatches found in cohort.
- Three support follow-ups continue via the Support queue.
- Postmortem and action items have separate owners.

Never claim all support cases are closed.

## 14. Common Mistakes When Verifying Recovery

| Mistake | Why It Is Dangerous | Right Practice |
| --- | --- | --- |
| Alert off = RESOLVED | Alerts can clear before service/data recover | Verify gates and stable windows |
| One green window suffices | Does not prove sustained stability | Require multiple consecutive windows |
| Desired config = effective config | Some instances may not have converged | Inspect runtime/process state |
| Queue depth falling = healthy queue | Messages may have moved to DLQ or been dropped | Cross-check completion, DLQ, and business outcomes |
| HTTP 200 = payment success | Provider side effects may still be unclear | Reconcile provider/ledger |
| Counting UNKNOWN as failure | Wrong business outcome; invites duplicate retries | Keep `UNKNOWN` until evidence arrives |
| Counting UNKNOWN as success | Masks transaction/data risk | Never close gates before disposition |
| Ignoring near-threshold headroom | Next ramp step can trigger recurrence | Watch trends alongside hard guardrails |
| Leaving residuals unowned | Issues resurface after incident closure | Assign owner, deadline, tracking, and reopen conditions |
| Sending RESOLVED before stakeholder sync | Teams hold conflicting statuses | Align source of truth and communications |
| Closing incident = closing postmortem | Action items get forgotten | Separate postmortem handoff |

## 15. Handoff and Postmortem After Closure

### 15.1. Minimum Handoff

- Final scope and impact window.
- Mitigation, `T_apply`, and `T_effective`.
- Recovery observation windows.
- Post-recovery service config/capacity.
- Final impact cohort disposition.
- Residuals and customer/support follow-ups.
- Owners, deadlines, and tracking links.
- Dashboard/query/evidence snapshots.
- Decision log and communication history.
- Reopen/escalation conditions.

### 15.2. Postmortem Questions

- Did alerts detect accurately and early enough?
- How long until mitigation became effective?
- Were recovery criteria defined upfront?
- Did the controlled ramp expose headroom/queue trends?
- Were telemetry freshness and coverage trustworthy?
- Did business reconciliation separate attempts from logical operations?
- Did any `UNKNOWN` linger or lack an owner?
- Were customer/support communications accurate?
- Were residuals handed off cleanly?
- What changes do runbooks and recovery gates need?

Focus on systems, conditions, and decisions; never blame individuals for calling `HOLD` or halting a ramp on a safety gate.

### 15.3. Verifiable Improvement Actions

| Finding | Action | Completion Evidence |
| --- | --- | --- |
| Unclear recovery gates | Add thresholds, sources, and windows to runbook | Tabletop reaches right decision |
| Ramp ignored headroom | Add per-stage capacity gate | Game day injects headroom drop |
| Unowned unknowns | Require reconciliation owner and next review | Audit impact register |
| Alerts clear before business outcomes mature | Separate service recovery from business closure | Test delayed provider outcomes |
| Support notified late | Prepare approved resolution snippet and handoff | Review ticket timestamps |
| Residuals forgotten | Require tracking link, deadline, and escalation | Handoff audit |
| Stable window lacked samples | Add sample floor and freshness gate | Low-volume tabletop |

## 16. Self-Check Exercises and Suggested Answers

**Ex 1 – Mitigated vs. recovered.** Worker cap lowered DB wait, yet concurrency sits at 20 vs. baseline 80. Can we call it fully recovered?

**Hint:** Not yet. Mitigation is effective, but capacity remains capped; run a controlled ramp and verify within the normal operating envelope.

**Ex 2 – Compute error ratio.** 40 errors out of 5,000 requests. Ratio?

**Hint:** 40 / 5,000 = **0.8%**.

**Ex 3 – Stable window.** One 10-minute window passes thresholds. Enough to resolve per exercise?

**Hint:** No. Three consecutive 10-minute windows at baseline capacity are required, alongside sample/freshness gates.

**Ex 4 – Sample floor.** A window has 120 requests and 0% errors. Result?

**Hint:** `HOLD`/`INSUFFICIENT_SAMPLE` because it is below the 500 minimum; not `PASS`.

**Ex 5 – Stale telemetry.** Dashboard reports 0 errors, timestamp 8 minutes old vs. 2-minute limit. Result?

**Hint:** `STALE`/`HOLD`; check independent sources and never treat zero as evidence.

**Ex 6 – Desired vs. effective.** Control plane shows concurrency 40, yet two workers have not applied the config. Continue ramp?

**Hint:** No. Hold the current stage, resolve partial convergence, and verify across full scope.

**Ex 7 – Headroom.** Hard minimum 25%, observed 24%. p99 looks fine. Decision?

**Hint:** `HOLD` or roll back stage per runbook; a hard capacity gate was breached.

**Ex 8 – Queue depth.** Depth drops while DLQ grows. `PASS`?

**Hint:** No. Inspect completion rates, DLQ, and business outcomes.

**Ex 9 – Payment timeouts.** 18 operations are `UNKNOWN`. Bulk retry to "clear the backlog"?

**Hint:** No. Reconcile provider/ledger first; retries risk duplicate side effects.

**Ex 10 – Disposition.** 1,110 not captured, 132 captured delayed, 18 `UNKNOWN`; reconciliation finds 12 not captured and 6 captured delayed. Final totals?

**Hint:** 1,122 confirmed not captured; 138 captured with delayed confirmation; `UNKNOWN`=0; total 1,260.

**Ex 11 – Attempts vs. customers.** 1,260 affected attempts and 820 account keys. Can we report 1,260 customers?

**Hint:** No. 1,260 are attempts; 820 are unique accounts by pseudonymous key, not necessarily unique individuals.

**Ex 12 – Duplicate check.** Provider ledger matches 138 captures, though duplicates were not checked. Close correctness gate?

**Hint:** Not yet. Verify uniqueness/side effects and cross-check local/provider ledgers by operation ID.

**Ex 13 – Stable at reduced capacity.** Three green windows at concurrency 20 vs. baseline 80. What is missing?

**Hint:** Controlled ramp and stable observation at baseline/approved operating capacity—or explicit owner acceptance of degraded capacity per policy.

**Ex 14 – Queue trend.** Queue age rises 42 → 48 → 65 seconds, still under 120. What to do?

**Hint:** Look beyond thresholds; inspect arrival/completion rates and watch closely. If the trend keeps worsening or hits the gate, `HOLD`/roll back.

**Ex 15 – DLQ.** Five new DLQ messages while request SLIs look healthy. Resolve?

**Hint:** Not before triaging DLQ messages and verifying business outcomes; the DLQ gate has not passed.

**Ex 16 – Support residuals.** Three support cases remain open, though transaction states are confirmed and Support owner accepted deadlines. Resolve?

**Hint:** Under exercise policy, yes, with explicit residual handoff; if organizational policy requires all tickets closed, keep the incident open.

**Ex 17 – Financial reconciliation.** Provider/local ledger counts match, yet amounts differ. Conclusion?

**Hint:** `HOLD` business/finance gate; matching counts do not prove amounts, currencies, fees, or refunds match.

**Ex 18 – Customer communication.** Dashboards look stable while reconciliation is unfinished. Send `RESOLVED`?

**Hint:** No. Send a `MONITORING` update explaining technical signals and pending business outcomes, plus next update time.

**Ex 19 – `T_apply` vs. `T_effective`.** Cap command ran at 09:24; workers converged at 09:32. Effective mitigation timestamp?

**Hint:** 09:32. Record `T_apply` and `T_effective` separately.

**Ex 20 – Reopen.** After resolving, 5xx breaches the gate in the same region. What next?

**Hint:** Trigger re-escalation/reopen per policy, start a new timeline linked to the prior incident, check for regression, and engage an IC.

**Ex 21 – Monitoring vs. closed.** Service recovered, yet 18 `UNKNOWN`s remain. Proper state?

**Hint:** Keep `MONITORING`/incident open per policy; assign Payment owner and next review. Never close the business gate.

**Ex 22 – Stable windows.** Three windows show two `PASS` and one `HOLD` from missing telemetry. Valid stable window?

**Hint:** No. Three valid consecutive windows are required; `HOLD` does not count as `PASS`.

**Ex 23 – Resolution scope.** Region A recovered while Region B has not been checked. Claim full service recovery?

**Hint:** No. Conclude only for verified Region A/route/cohort; explicitly note unverified scope.

**Ex 24 – Write IC decision.** Draft the 11:40 decision for this case in 2–4 sentences.

**Hint:** "IC confirms the checkout payment API in region A has recovered across the 09:00–09:32 ICT impact window. Three consecutive windows from 11:00–11:30 at baseline concurrency 80 passed SLI, latency, DB capacity, queue, and telemetry gates; all 1,260 attempts reached final disposition with zero duplicates or mismatches found in the cohort. Incident transitions to `RESOLVED` at 11:40 ICT; three support follow-ups are handed off to the Support owner with deadlines and tracking records. Postmortem owner and reopen criteria are recorded in the incident record."

---

**Remember:** **Verifying recovery, monitoring stability, and closing an incident** require evidence across multiple layers: service signals, capacity/dependencies, queues, data correctness, customer handling, and communications. Separate `MITIGATED` from `SERVICE RECOVERED`, `MONITORING` from `RESOLVED`, and `RESOLVED` from `CLOSED`. Close only when stable windows are valid, operating state is verified, impact cohorts are dispositioned, residuals have owners, and the IC logs an evidence-backed decision. Whenever `UNKNOWN`s remain or telemetry is untrustworthy, hold a safe state and continue verifying.
