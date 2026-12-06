# Writing Verification Steps with Input Signals and Expected Outputs

## Learning Objectives

After this lesson, learners can:

- Write a runbook verification step clear enough for the on-call responder to know what to check, in what scope, using which signal, and how to interpret the result.
- Define the input signal along with source, unit, time window, freshness, scope, and data validity conditions.
- Write expected output with thresholds, states, tolerances, and PASS/FAIL/UNKNOWN conditions.
- Distinguish a command succeeding from the service state actually meeting requirements.
- Design safe handling branches when results are valid, invalid, missing, conflicting, or over threshold.
- Include preconditions, permissions, safety guards, stop conditions, evidence, and owners in each risky step.
- Order checks from scope verification, signal observation, and dependency/data checks to mitigation or recovery confirmation.
- Test runbooks using tabletop/game days and improve them after incidents in **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Why must a verification step have an input signal and expected output?

A runbook saying “check database”, “inspect queue”, or “confirm service is healthy” is not enough for responders to act consistently. Two engineers could open two different dashboards, select two different time ranges, and reach opposite conclusions. One might see a green metric and proceed with recovery, while in reality the metric has no traffic or the exporter has stopped sending data.

A good verification step must connect three parts:

1. **Input signal:** what evidence should be observed, where does it come from, and is it valid?
2. **Expected output:** what result is considered normal, abnormal, insufficient data, or dangerous?
3. **Next action:** which action, responsible person, and stop point does each result type lead to?

In **DEVOPS_INCIDENT_MANAGEMENT**, runbooks are used under time pressure, possibly by someone who did not directly build the service. Therefore, verification steps must reduce guesswork and help the responder produce reproducible conclusions.

Insufficient example:

> Check DB pool. If okay, continue.

Actionable example:

> Over the last 5 minutes, inspect `db_pool_wait_seconds` p95 for the checkout pool in region A. The source must have updated within the last 2 minutes and have at least 100 observations. PASS if p95 is under 50 ms and active connections remain under 80% of the limit. HOLD if samples are insufficient or metrics are stale. FAIL if p95 is 50 ms or higher in two consecutive windows. STOP recovery immediately if exceeding the 100 ms hard cap or if checkout error rate exceeds the hard-stop threshold. Record timestamp, dashboard link, and verifier.

The thresholds above are training examples; production must pull from the service's SLOs, capacity tests, and policy.

> **Principle:** Do not write “check X”. Write “observe signal Y in scope Z; data is valid when A; PASS when B; if C then HOLD/STOP and perform action D”.

### 1.1. Check steps, action steps, and decision steps

| Step type | Purpose | Example |
| --- | --- | --- |
| **Check** | Collect and interpret evidence | Read p99 latency of checkout route over 5 minutes |
| **Action** | Change state in a controlled manner | Pause replay lane per IC instruction |
| **Decision** | Choose branch based on results | If queue age exceeds threshold, keep worker cap |
| **Verification** | Confirm the action took effect | Check that workers actually received the new concurrency |

A command returning exit code 0 only proves the command completed as reported by the tool. It does not prove every instance received the config, the queue stopped, payments reconciled, or users stopped seeing errors.

### 1.2. A runbook must help the responder answer

- Which service, region, route, or cohort am I checking?
- What does this signal measure and what is its unit?
- How fresh is the data?
- How many samples or windows are needed?
- What result is PASS, FAIL, UNKNOWN, or INVALID?
- What result requires stopping immediately?
- Which actions am I authorized to perform?
- Who needs to be paged when results are unexpected?
- What evidence must be saved for others to verify?

## 2. Standard structure of a check step

A verification step can use the following structure:

| Component | Content to record |
| --- | --- |
| Step ID/title | Easy-to-find code and action name |
| Purpose | The question this step needs to answer |
| Scope | Service, environment, region, route, cohort, queue, or version |
| Preconditions | Conditions before running |
| Input signal | Metric, log, event, state, or business outcome |
| Source | Dashboard, query, API, audit store, or confirming person |
| Window/freshness | Measurement interval and maximum data age |
| Sample/denominator | Minimum observations and counting unit |
| Procedure | Specific operations/commands/queries |
| Expected output | Expected value, state, range, or invariant |
| Decision branches | PASS, FAIL, HOLD, UNKNOWN, INVALID |
| Safety/stop | Stop conditions and prohibited actions |
| Evidence | Timestamp, output, query version, link, and executor |
| Owner/escalation | Accountable person and support escalation route |

Not every step needs every field at the same level of detail. A simple dashboard read can be concise; a step changing routing, databases, or payment states must have complete preconditions, approvals, safety, and verification.

### 2.1. Purpose must be an answerable question

Good:
- “Confirm whether checkout 5xx in region A exceeds the incident threshold.”
- “Determine whether queue oldest age is increasing despite workers being paused.”
- “Check whether all workers in scope have applied the concurrency cap.”
- “Reconcile UNKNOWN payment operations against the provider ledger.”

Weak:
- “Check checkout.”
- “Look at database.”
- “Make sure everything is fine.”

A clear purpose tells the responder why the step exists and keeps them from getting lost in unrelated dashboards.

### 2.2. Scope must be specific enough

Record at minimum:
- Environment: production, staging, or sandbox.
- Service/component.
- Region/zone/cluster.
- Route, queue, job class, or dependency.
- Version/config/feature cohort if a rollout is active.
- Time range and timezone.

Do not check a global metric and conclude a region is safe if the failure is isolated to one region. Do not use staging to claim production has recovered.

### 2.3. Preconditions must state safety requirements

Examples:
- Run read-only queries only.
- Verify correct environment and account.
- Obtain Incident Commander or approver authorization before making changes.
- Do not run replay while UNKNOWN payments remain.
- Record baseline and mitigation state.
- Have rollback/stop path and executor ready.

If preconditions are not met, the result is BLOCKED/HOLD; do not skip them to continue.

## 3. Selecting the right input signal

### 3.1. Commonly used signal groups

| Group | Example signals | Question |
| --- | --- | --- |
| User-facing | 5xx, timeout, p95/p99, success SLI | Are users completing the journey? |
| Capacity | CPU, memory, GC, DB pool wait, thread saturation | Is there headroom remaining? |
| Dependency | Provider 429/5xx, latency, circuit breaker | Are external dependencies healthy? |
| Queue/workload | Depth, oldest age, consumer lag, retry rate | Is work being processed on time? |
| Data correctness | Duplicate, mismatch, UNKNOWN, checksum | Are business outcomes accurate? |
| Deployment/config | Version distribution, config generation, flag state | Where has the change applied? |
| Telemetry health | Scrape freshness, exporter heartbeat, missing series | Is there enough data to conclude? |
| Business | Payment final state, order transition, settlement | Are final outcomes confirmed? |

A check may need multiple complementary signals. For instance, checkout latency might be normal while final payment states remain UNKNOWN; checking latency alone is insufficient to conclude correctness.

### 3.2. Signals must have units and semantics

Specify clearly:
- Counter, gauge, histogram, event, or state.
- Units: requests/s, milliseconds, seconds, bytes, operations, jobs.
- Numerator and denominator.
- Event time vs. ingest time.
- Counting attempts vs. logical operations.
- Whether the metric includes retries, synthetic traffic, or rejected requests.

Do not use two metrics with different semantics in the same ratio. Do not call an attempt count a customer count.

### 3.3. Signal sources and authority

Examples:
- Prometheus/Grafana for service metrics.
- Access-controlled logs/traces for request investigation.
- Queue console/API for backlog and consumer state.
- Deployment/control plane for desired config.
- Process/runtime metrics for effective config.
- Provider ledger or operation ledger for final financial outcomes.
- Audit store for data/security evidence.

Note which source is authoritative for each type of conclusion. The control plane may say a config was requested; process-level metrics show whether the config actually took effect.

### 3.4. Freshness and coverage

A signal is only valid if data is fresh enough and covers the right scope:
- Scrape interval and scrape lag.
- Ingest/processing delay.
- Missing series or exporter heartbeat.
- Sampling rate.
- Region/instance coverage.
- Counter resets.
- Retention and watermarks.

If a dashboard has no data, do not assume the value is zero. Distinguish:
- **FRESH:** data within freshness limit.
- **STALE:** data older than limit.
- **MISSING:** no series/events present.
- **PARTIAL:** only part of the scope has data.
- **INVALID:** wrong schema, unit, or filter.

### 3.5. Setting a sample floor

A percentage over 8 requests does not carry the same confidence as a percentage over 8,000 requests. The verification step should state:
- Minimum sample size.
- Denominator.
- Number of consecutive windows.
- Which cohorts require sufficient samples.
- How to handle low-volume services.

If samples are insufficient, the result is INSUFFICIENT_SAMPLE/HOLD. Synthetic checks or controlled testing may be used if policy permits; do not generate synthetic production load just to hit sample counts.

## 4. Writing verifiable expected outputs

### 4.1. Expected output is not just “OK”

A good expected output states:
- Expected metric/state.
- Threshold or invariant.
- Scope and window.
- Sample size.
- Freshness.
- Business/correctness conditions if relevant.

Examples:
- PASS: checkout 5xx below 1% across two 5-minute windows, each with at least 500 eligible requests, telemetry fresh within 2 minutes.
- FAIL: checkout 5xx at 1% or higher across two windows with sufficient samples.
- STOP: duplicate capture confirmed at any time.
- HOLD: sample below 500 or cohort not yet mature.
- INVALID: numerator/denominator use two different cohorts.

Thresholds must come from the service SLO/runbook owner; do not copy these examples into production.

### 4.2. Distinguishing PASS, FAIL, HOLD, UNKNOWN, and INVALID

| Result | Meaning | Action |
| --- | --- | --- |
| **PASS** | Valid data, sufficient sample, within threshold | Proceed to next step if other gates also PASS |
| **FAIL** | Valid data, sufficient sample, violates criteria | Follow defined handling/mitigation branch |
| **HOLD** | Conditions not yet met or outcomes pending | Wait, gather more evidence, or page owner |
| **UNKNOWN** | Cannot determine state from available evidence | Stay safe, query authoritative source |
| **INVALID** | Data/query/scope has wrong semantics | Fix source/query; do not use result for decisions |

Do not force UNKNOWN into PASS/FAIL. Missing data is an actionable result.

### 4.3. Thresholds, tolerance, and hysteresis

Record:
- Immediate hard thresholds.
- Statistical thresholds across multiple windows.
- Tolerance for measurement jitter.
- Hysteresis to prevent flapping.
- Cooldown after changes.
- Reset/exit conditions.

Hard safety signals such as duplicate payments, wrong-tenant access, or data corruption must not wait for multiple windows. Hysteresis is only appropriate for noisy metrics that can be evaluated over time.

### 4.4. Expected output must reflect business intent

For example, an API returning HTTP 200 does not prove a payment was captured. If the step's purpose is to confirm payment, expected output must come from provider/ledger state by operation ID, not just the HTTP response.

A decreasing queue depth also does not prove work succeeded; messages might be dead-lettered or dropped. You must check completion, retries, DLQ, and business outcomes.

## 5. Designing decision branches and next actions

### 5.1. Every result must lead to an action

| Result | Next action | Owner |
| --- | --- | --- |
| PASS | Record evidence and proceed to next step | On-call responder |
| FAIL | Activate mitigation/escalation per runbook | IC/technical lead |
| HOLD | Wait for sample, propagation, or maturity; set review time | Signal/business owner |
| UNKNOWN | Halt decisions depending on this result; query authoritative source | Domain owner |
| INVALID | Fix query/scope/schema and re-run safely | Signal owner |
| STOP | Halt risky recovery/action, protect state | IC/executor |

Do not write “if fail, handle it”. Specify the action, executor, conditions, and verification step.

### 5.2. Using a decision table

A decision table avoids vague conditional phrasing:

| DB pool wait p95 | Checkout 5xx | Telemetry | Result |
| --- | --- | --- | --- |
| Under 50 ms | Under 1% with sufficient sample | Fresh, full scope | PASS |
| 50 ms or more in 2 windows | Any | Fresh | FAIL: keep/restore worker cap |
| Above 100 ms hard cap | Any | Fresh or corroborated | STOP immediately |
| Any | Any | Stale/Missing | HOLD; do not expand recovery |
| Below threshold | Insufficient sample | Fresh | HOLD |

Thresholds are examples only; hard stops must be based on real capacity/safety policy.

### 5.3. Ordering checks by dependency

Typically, you should:
1. Verify incident ID, environment, scope, and time.
2. Check telemetry health/freshness.
3. Check user-facing signals and impact.
4. Check capacity/dependencies/queues.
5. Check data/business correctness.
6. Verify mitigation/recovery actions took effect.
7. Lock in decision, owner, and evidence.

Order may change by incident. If a hard safety signal appears, handle it immediately; do not wait to finish the checklist.

### 5.4. Do not turn a runbook into a blind sequence

Every step must include the right to stop:
- If scope is wrong, stop.
- If telemetry is invalid, do not infer.
- If a hard safety trigger appears, halt recovery.
- If a command has unexpected side effects, stop and notify the IC.
- If results conflict, hold safe state and call the domain owner.

```mermaid
flowchart TD
    A[Confirm incident, environment and scope] --> B[Check telemetry freshness and coverage]
    B --> C{Input valid and sample sufficient?}
    C -- No --> H[HOLD or mark INVALID; assign signal owner]
    C -- Yes --> D[Run bounded check and capture evidence]
    D --> E{Compare with expected output}
    E -- PASS --> F[Record result and continue]
    E -- FAIL --> G[Follow mitigation/escalation branch]
    E -- UNKNOWN --> H
    E -- Hard safety breach --> I[STOP risky action and invoke safety procedure]
    G --> J[Verify effective state and business outcome]
    F --> K[Check next required gate]
    H --> K
    I --> J
    J --> K
```

## 6. Writing safe procedures and commands

### 6.1. Commands must have context

Before a command:
- Environment/account/cluster clear.
- Namespace/project/region clear.
- Read-only vs. mutating labeled.
- Required permissions.
- Time range/filter/limit.
- How to verify output.
- How to stop if scope is wrong.

Read-only Kubernetes example:

```bash
kubectl --context prod-region-a -n checkout get pods -l app=checkout-api -o wide
```

Expected output:
- Lists only pods belonging to checkout-api in production region A.
- Pod count and READY count match desired replicas.
- No pods stuck in prolonged CrashLoopBackOff/Pending.
- Image/version matches the rollout under investigation.

Do not use `kubectl delete`, `scale`, or `rollout undo` inside a check step. Those are separate action steps requiring approval, scope, safety, and verification.

### 6.2. Queries should be bounded and read-only

Illustrative SQL example:

```sql
SELECT
    status,
    COUNT(*) AS operation_count
FROM payment_operation_ledger
WHERE updated_at >= :window_start
  AND updated_at < :window_end
  AND region = :region
GROUP BY status;
```

Expected output:
- Reads only a defined time range and region.
- Returns logical operation counts by final status.
- Keeps UNKNOWN/PENDING in separate groups.
- Query runs on an approved read replica/warehouse if primary is under load.

Do not use `SELECT *` or unbounded queries on large tables during an incident.

### 6.3. Recording reproducible outputs

Save:
- Command/query and version.
- Parameters/filters used.
- Timestamp/timezone.
- Source and scope.
- Output count/state.
- Executor.
- Incident ID and step ID.

Do not paste secrets, tokens, or PII into broad incident records. Use access-controlled evidence links.

## 7. Verification steps by system layer

### 7.1. Verifying service and request path

**Input signals**
- Request count, 5xx/timeout ratio.
- p95/p99 latency.
- Synthetic probe or user journey check.
- Region/route/version distribution.

**Expected output**
- Metrics fresh and sufficient sample.
- Cohort/scope matches incident.
- Error rate/latency within SLO or documented threshold.
- Rejected/deferred requests measured separately.

**Branches**
- PASS: continue checking dependencies and business outcomes.
- FAIL: identify route/cohort, call technical lead, and apply approved mitigation.
- HOLD: low traffic or insufficient sample.
- INVALID: dashboard filter does not match scope.

### 7.2. Verifying capacity

**Input signals**
- CPU/memory/GC.
- DB pool active/wait.
- Thread/worker saturation.
- File descriptors/network connections.
- Autoscaling desired vs. actual.

**Expected output**
- Headroom remains above guardrail.
- No saturation trend.
- Desired and actual replicas/concurrency converge.
- No resource leak growing over time.

If capacity exceeds hard limits, stop recovery/ramp per policy before waiting for user SLIs to degrade.

### 7.3. Verifying dependencies

**Input signals**
- Dependency latency/errors/429.
- Quota remaining/Retry-After.
- Circuit breaker state.
- DNS/TLS/connectivity.
- Provider status or contract-specific response.

**Expected output**
- Dependency within quota and timeout budget.
- Retry amplification not increasing.
- Circuit breaker state appropriate.
- Fallback has verified semantics and capacity.

Do not conclude a dependency is healthy just because a health endpoint returns 200; a health endpoint may not test quota, write paths, or business operations.

### 7.4. Verifying queues and workers

**Input signals**
- Queue depth and oldest age.
- Consumer lag/in-flight.
- Completion, retries, DLQ.
- Worker effective concurrency and lease/fencing state.

**Expected output**
- Queue age within deadline.
- Completion rate matches arrival rate.
- No poison messages or unusual DLQ growth.
- Workers received config and no stale workers write outside leases.

Queue depth dropping is not enough; completed outcomes and DLQ must be checked.

### 7.5. Verifying data/business correctness

**Input signals**
- Operation ledger.
- Provider final status.
- Reconciliation mismatches.
- Duplicate side effects.
- Order/inventory/payment state transitions.

**Expected output**
- Every operation in scope has a disposition or is held UNKNOWN/PENDING with an owner.
- No new duplicate/incorrect side effects.
- Valid state transitions.
- Reconciliation coverage sufficient for the decision being made.

Hard correctness breaches must trigger safety procedures immediately.

### 7.6. Verifying deployment/configuration

**Input signals**
- Desired config generation.
- Effective config per process/instance.
- Version distribution.
- Feature flag state.
- Traffic split and rollout status.

**Expected output**
- Actual state converges within scope.
- No instances running unexpected versions/configs.
- Traffic split matches canary plan.
- `T_effective` recorded separately from `T_apply`.

Control plane accepted does not mean processes have received the config.

## 8. Hypothetical case study: runbook checking checkout degradation

> **The service, figures, thresholds, and timings below are training assumptions.** Do not use them directly as SLOs or production thresholds.

### 8.1. Context

Checkout API in region A sees rising 5xx and latency while reconciliation workers are running. The IC needs a runbook to help the responder verify scope, inspect signals, and decide whether to hold mitigation.

Training threshold assumptions:
- Checkout 5xx: under 1% in a 5-minute window and minimum 500 requests.
- Checkout p99: under 700 ms.
- DB pool wait p95: under 50 ms; hard stop at 100 ms.
- Queue oldest age: under 120 seconds.
- Telemetry freshness: no older than 2 minutes.
- Duplicate payments: immediate hard stop if confirmed.

### 8.2. Check sequence and results

| Step | Input signal / procedure | Expected output | Observed result | Decision |
| --- | --- | --- | --- | --- |
| C-01 Scope | Incident ID, service, region, route, environment | Production, checkout, region A, payment route | Matches incident | PASS |
| C-02 Telemetry | Scrape freshness, target health, sample count | Fresh ≤2 min, at least 500 requests | Fresh 30 sec, 5,000 requests | PASS |
| C-03 User impact | 5xx/eligible requests, p99 over 5 min | 5xx <1%, p99 <700 ms | 410/5,000 = 8.2%; p99 1,800 ms | FAIL |
| C-04 Capacity | DB pool wait p95, active/limit | p95 <50 ms, sufficient headroom | 92 ms, rising over two windows | FAIL |
| C-05 Queue | Oldest age, completion, DLQ | Age <120 sec, DLQ stable | 210 sec, DLQ flat | FAIL: backlog |
| C-06 Dependency | Provider 429/latency/Retry-After | Within budget | 429s rising; needs provider SME check | HOLD |
| C-07 Mitigation | Effective worker concurrency, replay state | Cap applied; replay paused | Workers still 80, replay running | FAIL |
| C-08 Safety | Duplicate/mismatch in operation ledger | No hard correctness issue | No duplicates detected; 18 operations UNKNOWN | HOLD for outcome |
| C-09 Recheck | After mitigation effective, re-run C-03–C-08 | SLI/capacity/queue pass; outcomes classified | Service signals improved; UNKNOWN has owner | HOLD recovery completion |

Calculating user impact:

```text
5xx ratio = 410 / 5,000 * 100 = 8.2%
```

The responder must not conclude “410 payment transactions failed” from the 5xx metric. Those are failed HTTP requests; logical operation final state requires ledger/provider reconciliation.

### 8.3. Action after checks

The IC assigns Operations to reduce worker concurrency from 80 to 20 and pause the replay lane using a separate action runbook. After the action, the executor records `T_apply`; the signal owner verifies:
- Effective concurrency across all workers in scope is 20.
- Replay lane is in PAUSED state.
- No old workers continue processing outside leases.
- DB pool wait p95 drops below 50 ms.
- Checkout 5xx and p99 return within threshold in a window with sufficient samples.
- Queue age begins decreasing; DLQ does not grow abnormally.
- The 18 UNKNOWNs have a Payment Operations owner and next review.

If the control plane reports concurrency 20 while process metrics still show 80, the action is not yet effective. Do not mark PASS.

### 8.4. Example results after mitigation

Assume a 5-minute window after config converges:
- 4,000 eligible checkout requests.
- 20 HTTP 5xx.
- p99 = 620 ms.
- DB pool wait p95 = 34 ms.
- Queue oldest age = 105 seconds and falling.
- Replay lane PAUSED.
- Worker effective concurrency = 20 across whole scope.
- 18 payment operations remain UNKNOWN, not yet counted as success/failure.

Calculation:

```text
5xx ratio = 20 / 4,000 * 100 = 0.5%
```

Service signals PASS against assumed thresholds, but business reconciliation remains HOLD. The IC can record service mitigated/monitoring in scope; do not declare payment outcomes completed.

### 8.5. What makes this example useful?

- Each check has specific input signals and expected outputs.
- Telemetry health is checked before trusting metrics.
- Request-level impact is not confused with transaction outcomes.
- Desired config is distinguished from effective config.
- Service signal PASS does not automatically close business correctness.
- UNKNOWNs have an owner and next review.
- Action and verification are separated into two steps.

## 9. Copyable check step templates

### 9.1. Text template

```text
STEP ID / TITLE:
PURPOSE:
SCOPE:
PRECONDITIONS:
INPUT SIGNAL:
- Metric/event/state:
- Source:
- Unit and semantics:
- Time window:
- Freshness limit:
- Sample/denominator:
PROCEDURE:
EXPECTED OUTPUT:
- PASS:
- FAIL:
- HOLD:
- UNKNOWN:
- INVALID:
SAFETY / STOP:
NEXT ACTION BY RESULT:
EVIDENCE TO RECORD:
OWNER / ESCALATION:
```

### 9.2. YAML template

```yaml
step_id: "C-DB-01"
title: "Check checkout database pool pressure"
purpose: "Determine whether DB pool contention threatens checkout"
scope:
  environment: "production"
  service: "checkout-api"
  region: "region-a"
  pool: "checkout-primary"
preconditions:
  - "Incident ID and region confirmed"
  - "Read-only dashboard/query access"
input:
  signal: "db_pool_wait_seconds"
  statistic: "p95"
  window: "5m"
  freshness_limit: "2m"
  min_observations: 100
  source: "approved metrics dashboard"
procedure:
  - "Filter production, region-a and checkout-primary"
  - "Read p95, active connections and configured limit"
expected:
  pass: "p95 < 0.050s and active connections < 80% of limit"
  fail: "p95 >= 0.050s in 2 consecutive valid windows"
  stop: "p95 >= 0.100s or hard capacity limit breached"
  hold: "sample insufficient or telemetry stale/missing"
  invalid: "wrong region, pool or metric unit"
on_result:
  pass: "Record evidence and continue to next check"
  fail: "Notify IC; hold recovery and follow mitigation plan"
  stop: "Stop risky action and invoke approved safety procedure"
  hold: "Assign signal owner and review time"
  invalid: "Correct scope/query before using the result"
evidence:
  - "timestamp and timezone"
  - "dashboard/query link"
  - "scope, sample and output"
owner: "database on-call"
escalation: "incident-commander"
```

### 9.3. Evidence recording template

```text
Incident ID:
Step ID:
Executed by:
Timestamp / timezone:
Environment / scope:
Signal source / query version:
Window / freshness / sample:
Observed output:
Result: PASS / FAIL / HOLD / UNKNOWN / INVALID
Decision / next action:
Owner / next review:
Evidence link:
```

## 10. Writing expected outputs for difficult situations

### 10.1. Missing or stale telemetry

Do not write: “If no alerts appear, PASS.”

Write:
- PASS only when target health, scrape freshness, and sample size are sufficient.
- HOLD if series are stale/missing or coverage is partial.
- Check exporter heartbeat, synthetic probes, and independent sources.
- Do not turn missing into zero.

### 10.2. Insufficient traffic

If the service has low traffic:
- Record minimum sample and observation interval.
- Use synthetic journeys per policy.
- Extend the window if appropriate.
- Do not use percentiles over a few observations to reach conclusions.
- Clearly note unverified cohorts.

### 10.3. Delayed outcomes

If the business deadline is 10 minutes and ingest lag is 2 minutes:
- The cohort only matures after deadline plus lag.
- PENDING does not count as PASS.
- Separate service-level gates and business-level gates.
- Assign an owner to handle operations remaining UNKNOWN.

### 10.4. Conflicting results

Example:
- Dashboard shows queue depth decreasing.
- DLQ increases.
- Completion rate does not rise.

Do not cherry-pick a single green signal. The check step must require reconciling arrivals, completions, DLQ, and business outcomes. The result may be UNKNOWN/FAIL depending on semantics.

### 10.5. Hard safety signals

If there are duplicate payments, wrong-tenant access, or corruption:
- Immediately stop risky actions/recovery.
- Preserve evidence.
- Activate safety/security/payment procedures.
- Do not wait for sufficient samples or window completion.
- Continue only when an authorized owner approves.

## 11. Anti-patterns when writing verification steps

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| “Check service health” | No scope/criteria | Specify endpoint, region, signal, freshness, and expected output |
| “Green metric is OK” | May be no traffic/no data | Check sample, denominator, heartbeat |
| “Command exit 0 is success” | Desired state not yet effective | Verify runtime/process/business state |
| Thresholds without units | Wrong comparison | State ms, %, count, seconds, or bytes |
| No time window | Results hard to reproduce | State range and timezone |
| No UNKNOWN branch | Forces responders to guess | Add HOLD/UNKNOWN and owner |
| No stop condition | Continuing when dangerous | Separate hard safety gate |
| Unbounded query | Increases database load | Bounded time range, limit, read replica |
| Calling attempts “transactions” | Misreporting impact | Use accurate unit and dedup key |
| Not recording evidence | Cannot be audited | Save timestamp, query, output, executor |
| Expected output “no errors” | Undefined source/coverage | Specify event type, scope, threshold, and sample |
| Mixing checks and actions | Unintended changes | Separate read-only checks from mutating actions |

## 12. Organizing runbook sequence and handoff

### 12.1. Grouping steps by phase

An incident runbook can be divided into:
- **Orient:** confirm incident, scope, severity, owner.
- **Observe:** check telemetry, user impact, and capacity.
- **Diagnose:** check dependencies, queues, deployments, and data.
- **Mitigate:** execute approved actions.
- **Verify:** check effective state and outcomes.
- **Handoff/close:** hand over residuals, owner, next review, and re-escalation.

Each phase needs entry/exit criteria. Do not move to Mitigate just because one dashboard is red; sufficient scope, safety, and decision authority are required.

### 12.2. Do not repeat expensive checks

- Use a single snapshot timestamp for a group of queries sharing the same time window.
- Record outputs for subsequent steps to reuse while data remains fresh.
- Re-run when state changes or freshness expires.
- Do not have multiple people run the same heavy query.
- Designate one signal owner to aggregate results.

### 12.3. Handoff between on-call responders

Handoff requires:
- Steps marked PASS/FAIL/HOLD/UNKNOWN.
- Scope/time window and snapshot timestamp.
- Actions executed and `T_effective`.
- Checks not yet run and reasons.
- Residuals/UNKNOWNs, owner, and deadline.
- Hard stop/rollback criteria.
- Next review time and channel.
- Evidence links.

The incoming responder must be able to continue from recorded results without re-running everything or guessing what the previous person checked.

## 13. Testing and maintaining runbooks

### 13.1. Testing content

For each step, ask:
- Does a new on-call responder understand the purpose?
- Does scope accidentally exclude production/regions?
- Does the input signal have source and semantics?
- Is the query bounded/read-only?
- Does expected output have thresholds, units, and samples?
- Are PASS/FAIL/HOLD/UNKNOWN/INVALID branches complete?
- Are safety/stop conditions clear?
- Do owners/escalations work?
- Is evidence reproducible?

### 13.2. Game day

In staging/sandbox:
1. Make metrics stale to test HOLD.
2. Create a low-volume cohort to test sample floor.
3. Induce an error in only one region to test scope.
4. Have a command succeed while config has not propagated.
5. Make queue depth drop while DLQ increases.
6. Set a payment outcome to UNKNOWN.
7. Trigger a hard safety event to test stop conditions.
8. Have responders follow the runbook and record evidence.
9. Switch shifts mid-way to test handoff.
10. Record confusing steps and update the runbook.

Do not inject failures or create side effects in production without approved authorization, scope, stop conditions, and rollback.

### 13.3. Managing version and owner

Each runbook should have:
- Service owner.
- Technical reviewer.
- Incident process owner.
- Version and review date.
- Preconditions/environment.
- Links to approved dashboards/queries.
- Dependency/contact paths.
- Change history and update rationale.

After an incident, update steps that caused delays, wrong conclusions, or missing evidence. Do not alter production thresholds from a single incident without reviewing SLOs/capacity.

## 14. Postmortem and improving verification steps

### 14.1. Retrospective questions

- Which step lacked a clear input signal?
- Were data sources stale/missing or wrong scope?
- Did responders confuse attempts, operations, transactions, or customers?
- Did expected outputs include thresholds, units, samples, and time windows?
- Did a command succeed while actual state was not yet effective?
- Were UNKNOWN/HOLD branches defined?
- Was a hard safety trigger delayed for statistical windows?
- Did a query add load to the system?
- Was evidence sufficient for someone else to reproduce?
- Did owners/escalations respond on time?
- Did handoffs preserve step-by-step state?
- Did the runbook fail due to implicit knowledge assumptions?

Do not conclude “the responder did not read carefully”. Investigate whether structure, signals, access, tooling, and decision paths supported doing the right thing under pressure.

### 14.2. Verifiable improvement actions

| Finding | Improvement | Verification method |
| --- | --- | --- |
| Unclear metric scope | Require service/region/route filters | Tabletop with single-region failure |
| Stale dashboard treated as zero | Add freshness/heartbeat gate | Turn off exporter in sandbox |
| Insufficient sample still PASS | Define sample floor | Test low-volume traffic |
| Desired config confused with effective | Add runtime config verification | Delay propagation |
| Queue depth drops while DLQ rises | Check completion and DLQ together | Inject poison message |
| UNKNOWN counted as failure/success | Outcome state model and owner | Simulate lost provider response |
| Query loads primary DB | Read replica, bounded query, limit | Query review/load test |
| Missing stop branch | Add hard safety gate | Inject duplicate/corruption |
| Evidence not saved | Evidence fields and timestamp | Handoff exercise |
| Runbook unusable across shift change | Test handoff with uninvolved person | Blind runbook walkthrough |

## 15. Checklist for writing a check step

- [ ] Step has an ID and an answerable question as its purpose.
- [ ] Scope includes environment, service, region, route/cohort.
- [ ] Preconditions and execution permissions are clear.
- [ ] Input signal specifies unit, semantics, source, and owner.
- [ ] Time window, timezone, and freshness limit are recorded.
- [ ] Sample/denominator and cohort are defined.
- [ ] Query/command is bounded, and read-only if purely a check.
- [ ] Expected output has values/thresholds/invariants.
- [ ] PASS, FAIL, HOLD, UNKNOWN, and INVALID are distinguished.
- [ ] Hard safety triggers have an immediate STOP branch.
- [ ] Every result has a next action and owner.
- [ ] Action steps are separated from check steps.
- [ ] Verification measures effective state, not just command response.
- [ ] Evidence has timestamp, query version, scope, and output.
- [ ] Escalation path and next review exist.
- [ ] Step has been tested via tabletop/game day.

## 16. Self-check exercises and suggested answers

**Exercise 1 – Vague step.** What is “Check database and confirm stable” missing?

**Hint:** Purpose, scope, input signal/source/unit/window/freshness/sample, expected output, decision branches, safety, evidence, and owner.

**Exercise 2 – Stale metric.** Dashboard displays 0 errors, but scrape timestamp is 12 minutes ago, freshness limit 2 minutes. Result?

**Hint:** STALE/HOLD, not PASS. Check exporter/heartbeat or an independent source.

**Exercise 3 – Low sample.** 12 requests in the window, p99 is below threshold. Can it PASS?

**Hint:** Only if the defined sample floor permits and an appropriate method exists; if 500 is required, then HOLD/INSUFFICIENT_SAMPLE.

**Exercise 4 – Denominator.** There are 410 5xx out of 5,000 eligible requests. Rate?

**Hint:** 410/5,000 × 100 = **8.2%**.

**Exercise 5 – Attempts vs. operations.** One logical operation has three attempts. What does a gateway metric count?

**Hint:** If the metric counts request attempts, record three attempts; do not interpret them as three logical operations.

**Exercise 6 – Command exit code.** A config update command returns exit code 0, but process metrics still show the old value. Result?

**Hint:** Action not yet effective. Verification FAIL/HOLD; check propagation and runtime state.

**Exercise 7 – Queue depth.** Queue depth drops from 1,000 to 100, while DLQ increases from 0 to 900. Does it PASS?

**Hint:** No. Messages may have been dead-lettered; check completions, DLQ, and business outcomes.

**Exercise 8 – DB pool.** p95 wait is 92 ms, PASS threshold under 50 ms, and hard stop 100 ms. Result?

**Hint:** FAIL if across two valid windows; has not reached the 100 ms hard stop. Hold/apply mitigation per approved branch.

**Exercise 9 – Hard safety.** A confirmed duplicate payment is detected. Wait for two windows?

**Hint:** No. STOP immediately and activate the payment/data safety procedure.

**Exercise 10 – UNKNOWN.** Provider has not returned final state for 18 operations. Count the 18 as failures?

**Hint:** No. Record UNKNOWN, assign owner and next review; do not use as PASS or confirmed failure.

**Exercise 11 – Scope.** Incident is only in region A, but the query omits the region filter. Use the result?

**Hint:** INVALID. Re-run the query with the right scope before deciding.

**Exercise 12 – Unit.** Metric records `db_pool_wait_seconds`, but the author compares against a 50-millisecond threshold without converting units. Risk?

**Hint:** Off by a factor of 1,000. State units clearly and normalize 50 ms = 0.050 s.

**Exercise 13 – Partial telemetry.** 8/10 instances have metrics; two instances are missing series. Conclusion?

**Hint:** PARTIAL/HOLD for whole scope; verify the two instances or limit conclusions to the covered portion.

**Exercise 14 – Dependency health.** Health endpoint returns 200, but provider 429s exceed quota. Does dependency PASS?

**Hint:** No. Health endpoint does not represent quota/write paths; check business/dependency signals.

**Exercise 15 – Query cost.** A query without a time filter scans an entire production table during an incident. How to fix?

**Hint:** Use bounded time range, partitions, limit/read replica, or an approved warehouse; assess query cost first.

**Exercise 16 – Expected output.** Is “No errors” sufficient as expected output?

**Hint:** No. Specify error class, scope, time window, threshold, sample, and freshness.

**Exercise 17 – Hysteresis.** p99 fluctuates around the 500 ms threshold. What can be applied?

**Hint:** Separate entry/exit thresholds, consecutive windows, and cooldown for noisy metrics; do not apply to delay hard safety stops.

**Exercise 18 – Business outcome.** API returns 200, but the payment ledger has no final state. Does the payment verification step PASS?

**Hint:** No. HTTP success does not prove capture; provider/ledger reconciliation is required.

**Exercise 19 – Precondition.** Runbook requires pausing replay, but IC approval is not yet obtained. What should the responder do?

**Hint:** HOLD, contact IC/authorized owner; only execute automatically if pre-approved by policy.

**Exercise 20 – Evidence.** Someone writes “DB fine at 10:00”. What needs to be added?

**Hint:** Metric/query, scope, window, sample, freshness, output, timezone, executor, and evidence link.

**Exercise 21 – Handoff.** Three steps PASS, one FAIL, and two UNKNOWN. How to write the handoff?

**Hint:** List each Step ID/result, scope/time, evidence, action/owner, unknown owner/next review, and stop conditions.

**Exercise 22 – Runtime config.** Control plane shows concurrency 20, while one worker still runs 80. Result?

**Hint:** FAIL/partial convergence; do not mark mitigation effective across whole scope. Isolate/bring the drifting instance to a safe state per runbook.

**Exercise 23 – Zero telemetry.** Query `increase(errors_total[5m])` returns 0, but request count is also 0. Does this prove zero errors?

**Hint:** No. There is no opportunity to observe; check traffic/synthetics/coverage and record INSUFFICIENT_SAMPLE.

**Exercise 24 – Write a check step.** Write a check step for checkout 5xx with a 1% threshold and minimum 500 requests.

**Hint:** “In production region A, read `increase(checkout_requests_total[5m])` and `increase(checkout_requests_5xx_total[5m])` from the approved dashboard. Verify data is fresh within 2 minutes, matches route/cohort, and denominator is at least 500 requests. PASS if 5xx ratio is under 1%; FAIL if 1% or higher in two sufficient-sample windows; HOLD if sample insufficient or telemetry stale; STOP if a hard safety signal appears. Record timestamp, scope, numerator/denominator, query link, and report to the IC per the corresponding branch.”

---

**Takeaway:** **Writing verification steps with input signals and expected outputs** turns operational experience into repeatable decisions. Every step must have a purpose, scope, preconditions, input signal/source/freshness/sample, procedure, expected output, PASS/FAIL/HOLD/UNKNOWN/INVALID branches, safety, next action, evidence, and owner. Verify command responses separately from effective state; do not treat no-data as zero, falling queue depth as job success, or HTTP 200 as business outcome. When evidence is lacking, hold a safe state, record UNKNOWN, and assign someone to verify instead of forcing responders to guess.
