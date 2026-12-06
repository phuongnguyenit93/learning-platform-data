# Setting Release Stop Signals and Rollback Thresholds

A release may start normally yet trigger failures once traffic increases, caches shift, a tenant cohort exercises a new feature, or a dependency experiences a different load profile. If the team evaluates dashboards by gut feeling alone, decisions to proceed or roll back become slow and inconsistent. Conversely, an overly sensitive threshold can mistakenly halt a healthy release due to normal fluctuations or faults unrelated to the new version.

A **release stop signal** is a condition indicating that a rollout should not expand further. A **rollback threshold** is a predefined condition for reverting traffic or systems to a safer state when evidence shows the release is causing degradation. The two decisions are related but not identical: stopping a rollout may require only holding the canary percentage to investigate; rolling back requires an action that alters deployed state.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, defining stop signals and rollback thresholds is part of evaluating operational readiness prior to production. The module covers ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response; therefore, each release requires measurable signals, authorized decision-makers, corresponding actions, and post-action verification evidence. Operational Readiness Review (ORR) must verify these conditions before permitting deployment.

There is no single set of percentage thresholds suitable for every service. Thresholds must reflect SLOs, baselines, traffic volume, criticality, observability, and change risk. Numerical values in examples only illustrate design patterns, not defaults to copy into production.

## 1. Distinguishing Decisions During a Release

A release workflow should clearly define the possible decisions when observing signals.

| Decision | Meaning | Common Action |
|---|---|---|
| Continue | Signals are within bounds with sufficient evidence | Advance to the next rollout step |
| Hold/Pause | Insufficient evidence or anomalous signal needing inspection | Hold current traffic share; do not expand further |
| Abort current step | Running step failed or missed a gate | Stop current rollout, keep stable version |
| Rollback | Evidence shows release causes risk and prior version remains safe | Revert traffic/artifact/config to prior state |
| Mitigate/Forward-fix | Rollback is unsafe or does not resolve root cause | Disable feature, shed load, hotfix, or deploy patch |
| Escalate | Impact exceeds routine decision authority | Trigger incident process and incident commander |

**Halting a rollout does not always mean rolling back.** If a canary raises an unexplained alert, holding the percentage to gather data may be right. If a release corrupts data or causes severe errors across all traffic, take emergency action per runbook and approved authority.

### 1.1. Three Layers of Conditions

- **Pre-deployment gate:** conditions that must pass before starting, such as signed artifacts, compatible migrations, ready dashboards, and rollback plans.
- **Progression gate:** conditions that must pass before raising traffic percentages or moving to the next cohort.
- **Rollback trigger:** conditions forcing a return to a safer state because release risk exceeds acceptable levels.

Separating these three layers avoids forcing a single threshold onto every stage. A minor test-environment error can block pre-production release; a canary signal may call only for a pause; a system-wide failure may trigger immediate rollback.

## 2. Starting from SLIs, SLOs, and Criticality

Release thresholds must reflect user and business impact. Infrastructure metrics aid diagnosis, yet should not replace SLIs describing service quality.

### 2.1. Identifying SLIs Relevant to the Change

Common SLIs:

| SLI | Measurement | Example Release Impact |
|---|---|---|
| Availability/success rate | Valid requests completing successfully / total valid requests | Rise in 5xx or business errors |
| Latency | p50/p95/p99 completion time | Slow queries, locks, serialization, or increased dependency calls |
| Correctness | Results matching invariants / total checked results | Successful response yet wrong data |
| Freshness | Data age or sync delay | Consumer lag or stale projections |
| Completion | Jobs finished before deadline / total due jobs | Stuck jobs or workflows |
| Saturation | Resource usage relative to capacity | Pools, CPU, queues, or connections hitting limits |

For asynchronous services, HTTP success rates may look healthy while queue backlogs and oldest message age climb. For financial services, a `200` response does not prove a transaction is accurate. Choose SLIs matching behaviors the release can affect.

### 2.2. Linking Thresholds to SLOs

If an availability SLO is 99.9% over a 30-day window, the corresponding error budget is 0.1% of events/requests as defined by the SLI. A release should not consume a large fraction of the error budget in a short window without an explicit decision.

Thresholds can use:

- Direct SLO violation levels.
- Error budget burn rate.
- Degradation relative to pre-release baseline.
- Divergence between canary and control/stable cohorts.
- Business invariants that must never be violated, regardless of aggregate SLO.

SLOs measure service targets over longer windows; release guardrails must react much faster when regressions appear. Never wait for the full SLO window to decide whether to halt a rollout.

### 2.3. Severity Classification

A severity matrix helps align responses:

| Level | Example Signals | Action |
|---|---|---|
| Critical | Data loss, incorrect transactions, unauthorized access exposure, widespread outage, or collapse of critical SLIs | Halt rollout and trigger emergency rollback/mitigation per runbook |
| High | Error/latency breaches severe thresholds and correlates with release | Pause immediately; roll back if confirmation criteria are met |
| Medium | Localized degradation, one cohort or dependency showing anomalies | Hold rollout, investigate, and evaluate further |
| Low | Minor fluctuations, within guardrails, no clear user impact | Continue monitoring or log; do not auto-rollback |

Severity must tie to impact and scope, not merely metric names. A minor bug in payment checkout can be far more severe than a large CPU jump that has not affected users.

## 3. Establishing Pre-Release Baselines

Regressions cannot be identified without knowing the service's normal operating state.

### 3.1. Baselines Must Be Representative

Collect baselines under matching conditions:

- Same time-of-day and seasonal traffic patterns.
- Same region, tenant class, endpoint, and workload class.
- Covering both normal periods and reasonable peaks.
- Including latency percentiles, not just averages.
- Including error rates, throughput, queue age, and saturation.
- Having sufficient samples to avoid concluding from a few requests.
- Recording concurrent dependency or infrastructure changes.

If an endpoint's baseline is 20 requests/minute, a single failure causes massive percentage swings. At low volume, use longer windows, synthetic probes, or explicit hard-failure rules; do not blindly apply the same statistical rules used for endpoints serving thousands of requests/second.

### 3.2. Using Comparable Baselines

Compare canary against the stable cohort over the exact same timeframe whenever possible. This isolates release impact from global traffic shifts, dependency outages, or external events. If no control cohort exists, compare against the nearest equivalent baseline and note limitations.

### 3.3. Baselines Must Be Versioned

Record timestamps, metric sources, dashboard/query configs, traffic filters, application versions, infrastructure versions, and exceptions. When SLOs or SLI formulas change, update guardrails and document differences; never silently alter thresholds mid-rollout.

## 4. Selecting Release Stop Signals

Good signals are measurable, backed by reliable data sources, tied to the change, and paired with an action.

### 4.1. User-Facing Signals

- Success rate or error rate of critical APIs.
- p95/p99 latency and timeouts.
- Rate of transactions completing accurately.
- Failure rates for payments, orders, or logins.
- Freshness and workflow completion times.
- Rate of users experiencing errors by cohort/region/tenant.

These are usually the most important guardrails because they reflect end results. Filter invalid requests or bot traffic per published SLI definitions to prevent out-of-scope traffic from skewing metrics.

### 4.2. Technical and Dependency Signals

- Database query latency, lock waits, deadlocks, and connection pool waits.
- HTTP/gRPC dependency errors, timeouts, rate limits, and circuit breaker states.
- Queue depth, oldest message age, consumer lag, and DLQ counts.
- CPU throttling, memory pressure, GC pauses, and restarts/OOMs.
- Thread pool saturation, rejected tasks, and event-loop delays.
- DNS/TLS failures, connection resets, and network retransmits.
- Replication lag, transaction log growth, and storage latency.

These signals often uncover root causes before user SLIs degrade severely. However, a rising technical metric does not always demand rollback. For instance, higher CPU post-release might reflect legitimate traffic growth; check headroom and SLI impact.

### 4.3. Business and Data Signals

- Rate of duplicate transactions or invalid states.
- Ledger discrepancies, monetary totals, or inventory count mismatches.
- Rate of workflows pending past deadline.
- Messages routed to DLQs or reprocessed.
- Schema discrepancies, abnormal nulls, or invariant violations.
- Rate of requests denied due to altered access permissions.

Some business conditions must act as hard stops. For example, if a release produces duplicate transactions or wrong balances, do not wait out a full latency window before halting.

### 4.4. Process and Safety Signals

- Canary health/readiness failures.
- Mandatory smoke test or synthetic transaction failures.
- Artifact, config, or schema version deviating from the release plan.
- Migrations exceeding time or lock budgets.
- Telemetry data loss preventing guardrail evaluation.
- Rollback mechanisms or deployment controllers malfunctioning.

Loss of observability can itself be a stop condition. If the team cannot confirm critical SLIs, do not expand exposure on the assumption everything is fine.

## 5. Designing Absolute and Relative Thresholds

Both threshold types complement each other.

### 5.1. Absolute Thresholds

Absolute thresholds set hard ceilings not to be crossed, for example:

- Error rate above 3% for 5 minutes.
- p99 latency above 1.5 seconds for 10 minutes.
- Incorrect transaction rate greater than 0.
- Oldest message age exceeding business deadlines.
- Database connection usage exceeding DBA-confirmed safe levels.

The advantage is clarity and ease of automation. The disadvantage is that a single absolute number may not fit endpoints with differing loads and characteristics.

### 5.2. Relative Thresholds

Relative thresholds compare against a baseline or stable cohort:

- Canary error rate exceeds stable cohort by a defined margin.
- p99 latency increases more than 50% over comparable baseline.
- Completion throughput drops while arrival rate holds steady.
- Consumer lag grows faster than normal.
- CPU or connection usage jumps significantly post-release.

Relative thresholds catch subtle regressions in services with tight SLOs, yet can misfire if baselines are unrepresentative or the control cohort is also impacted.

### 5.3. Combining Both

A guardrail can require both absolute and relative conditions to avoid false positives. For example: pause rollout if canary error rate exceeds stable cohort by at least 1 percentage point and surpasses 2% across two consecutive windows. This is illustrative only; tune to traffic, SLOs, and metric lag.

For hard invariants like corrupted data, permission leaks, or duplicate transactions, do not wait for relative comparisons or long windows. Trigger action immediately upon confirming a reliable signal.

## 6. Choosing Evaluation Windows and Signal Reliability

Thresholds cannot be separated from time windows and sample sizes.

### 6.1. Short vs. Long Windows

- Short windows detect sharp spikes quickly, fitting severe failures and high-traffic services.
- Long windows smooth noise and detect sustained degradation, fitting low traffic or cyclic behavior.
- Multi-window rules require bad signals across multiple windows to cut false positives while still reacting promptly.

Data loss or unauthorized access should not wait 10 minutes. A brief latency blip lasting seconds might be normal jitter. Distinguish hard stops from sustained-duration thresholds.

### 6.2. Minimum Sample Size

Percentiles and error rates are unreliable with tiny samples. Require a minimum request or event count per window. Without sufficient samples, report `INSUFFICIENT_DATA` rather than defaulting to pass.

At low traffic, supplement with synthetic checks or safe test transactions. Label synthetic tests separately rather than mixing them into user SLIs unless SLI definitions include them.

### 6.3. Telemetry Latency

Metrics can arrive delayed due to scrape intervals, aggregation, streaming pipelines, or alert evaluation. Document signal latency and time from event to on-call notification. If telemetry pipelines lag, the latest window may be incomplete.

Never auto-rollback merely because a dashboard looks blank. First distinguish zero traffic, lost telemetry, and zero errors. However, if mandatory release-guardrail telemetry fails, pause the rollout until an approved alternative evaluation method is available.

## 7. Using Error Budget Burn Rate as a Guardrail

Burn rate measures how fast error budget is consumed relative to the SLO-permitted rate. It is useful for detecting releases degrading reliability far faster than long-term budgets allow.

If an SLO allows a 0.1% error rate, observing a 1% error rate corresponds to a 10x burn rate against budget. Exact calculations depend on SLI definitions, SLO windows, and counted event types.

A policy may combine:

- High burn rate over a short window to detect rapid outages.
- Moderate sustained burn rate over a longer window to detect slow-burning regressions.
- Minimum traffic gates to prevent noisy ratios.
- Canary vs. stable cohort comparisons to isolate release-induced increases.

Burn rate does not replace hard business invariants. A single incorrect transaction may require an immediate stop even when error budget consumption is near zero.

## 8. Setting Guardrails by Canary Stage

Canary releases limit initial exposure and ramp up as evidence confirms safety.

Example progression:

```mermaid
flowchart TD
    A[Pre-deployment gates] --> B[Deploy to isolated canary]
    B --> C[Smoke and synthetic checks]
    C --> D{All hard gates pass?}
    D -->|No| X[Stop and investigate]
    D -->|Yes| E[1% traffic]
    E --> F[Evaluate guardrails]
    F --> G{Signals within limits?}
    G -->|No, uncertain| H[Pause at current exposure]
    G -->|Confirmed release regression| R[Rollback or mitigate]
    G -->|Yes| I[5% then 20%]
    I --> J[Repeat evaluation]
    J --> K{Pass?}
    K -->|No| H
    K -->|Yes| L[50% then 100%]
```

Percentages are illustrative. High-risk releases may need smaller steps; internal or feature-flagged releases may use different schemes. Each step must have minimum observation durations and sample counts.

### 8.1. Do Not Evaluate Aggregate Traffic Alone

A fault may impact only:

- One region or availability zone.
- One tenant tier or customer class.
- One endpoint, operation, or payment method.
- One client version or device type.
- One dataset or business state.

Dashboards must support slicing along meaningful dimensions while avoiding excessive cardinality. System-wide error rates can conceal severe outages in a small cohort.

### 8.2. Hold Duration Per Step

Hold the canary long enough to collect representative samples and cover key behaviors. For hourly jobs, observe at least one relevant job cycle. For cache warm-up, allow time for caches to stabilize. For changes with daily or billing-cycle effects, a few minutes is insufficient.

If traffic is too low to evaluate, keep exposure low and add synthetic or controlled tests. Never raise traffic merely because a wait timer expired.

## 9. Classifying Hard Stops and Soft Stops

### 9.1. Hard Stop

A hard stop is a condition requiring immediate halt once a signal is confirmed reliable. Examples:

- Critical data loss or corruption.
- Duplicate financial transactions or wrong amounts.
- Access control breaches or secret exposure.
- Inability to read/write essential data.
- Critical business flow unable to complete.
- Mandatory smoke tests for high-risk operations failing.
- Migrations exceeding approved lock/time budgets and impacting production.

Hard stops must define confirmation sources and safeguards against acting on faulty telemetry. Once confirmed, do not wait out full percentile windows.

### 9.2. Soft Stop

A soft stop signals a pause and investigation, usually bounded by time windows or combined conditions:

- p99 rises slightly without breaching SLO.
- CPU or connection pools climb rapidly while headroom remains.
- Error rate rises in one window with low sample size.
- A dependency shows elevated latency without causing user errors yet.
- Queue backlog grows during warm-up while staying within deadlines.

Soft stops typically hold the rollout percentage without expanding. After verifying root causes, the team may resume, adjust thresholds through formal process, or roll back.

### 9.3. Never Decide on a Single Technical Signal Alone

For instance, a 30% CPU jump could indicate a regression, or simply that the canary handles heavier requests. Pair CPU with throughput, latency, throttling, and the stable cohort. Conversely, if a business invariant is violated, do not wait for CPU or latency to move.

## 10. Defining Rollback Thresholds

A rollback threshold must clearly answer four points:

1. **Condition:** which metric, query, or event triggers it?
2. **Duration/samples:** how long must it persist or how many samples, except for hard stops?
3. **Scope:** canary, cohort, region, or full service?
4. **Action:** roll back artifact, shift traffic, disable feature, revert config, or forward-fix?

A trigger should be concrete enough that two different on-call responders reach the same decision from the same data.

### 10.1. Reference Threshold Examples

| Signal | Illustrative Pause/Rollback Condition | Notes |
|---|---|---|
| HTTP 5xx | Canary exceeds 2% over 5 minutes and clearly exceeds stable cohort | Requires minimum request count and excludes client errors |
| p99 latency | Breaches SLO or rises >50% over baseline for 10 minutes | Slice by endpoint/operation |
| Business completion | Completion rate falls below domain threshold | Use completion events, not HTTP responses alone |
| Queue oldest age | Exceeds business deadline or rises continuously | Evaluate producer/consumer rates |
| DB pool | Sustained pending acquires/timeouts and rising query latency | High pool utilization alone is insufficient |
| Data invariant | Single confirmed critical mismatch | Hard stop; halt immediately |
| Security | Single unauthorized request succeeds or secret exposed | Hard stop and incident response |
| Telemetry | Total loss of mandatory rollout signals | Pause until evaluation capability is restored |

These figures are illustrative examples. Owners must set thresholds grounded in baselines, SLOs, traffic volume, business risk, and actual detection latency.

### 10.2. Thresholds Must Map to Actions

Never create alerts just to turn dashboards red. Each threshold must specify:

- Who receives and confirms the signal.
- Whether pause/rollback is automatic or requires manual decision.
- Which dashboards or logs to inspect.
- Under what conditions the rollout may resume.
- Conditions for returning to a stable state.
- How decisions and timestamps are logged.

## 11. Distinguishing Release Regressions from External Incidents

Not every post-release error stems from the release. Dependency outages, traffic spikes, network incidents, or infrastructure changes can coincide in time.

To assess causality:

- Compare canary and stable cohorts over the same timeframe.
- Inspect artifact, config, feature flag, and infrastructure changes.
- Check whether affected endpoints/operations fall within code-change scope.
- Align metric timelines with deploy timestamps and traffic ramps.
- Check dependency and provider statuses.
- Check for the same error pattern on the prior version.
- Use traces, logs, and error fingerprints to spot newly introduced failures.

If all versions fail due to an external dependency, rollback may not help and can add extra load. If the canary fails markedly while the stable cohort stays healthy, evidence of a release regression is strong.

When cause is undetermined while impact grows, pause the rollout first. In severe incidents, prioritize reducing user impact; causal investigation can proceed in parallel with mitigation.

## 12. Choosing Rollback, Feature Disable, or Forward-Fix

Rollback is one option in a recovery plan, not always the safest action.

| Scenario | Typically Suitable Action | What to Verify |
|---|---|---|
| New binary causes faults, schema is backward-compatible | Roll back artifact/traffic to prior version | Old artifact, config, and dependencies remain compatible |
| New feature flag causes faults, base code is safe | Disable flag or lower exposure | Flag propagation and state of written data |
| New config causes faults | Revert config revision | Old config is valid and reloaded on all instances |
| Canary fails, stable unaffected | Stop canary and route traffic to stable | Traffic routing and session behavior |
| Migration altered data irreversibly | Forward-fix or compensation | Data invariants, compatibility, and owner approval |
| Critical security vulnerability | Disable path/credentials and deploy safe fix | Credential revocation, audit, and affected scope |
| External dependency failing on all versions | Shed load, circuit-break, or degraded mode | Rollback does not add load or break state |

Before release, establish rollback compatibility across application, schema, event formats, caches, and configs. If the prior version cannot read new data or events emitted under a new schema, rolling back the binary can worsen failures.

## 13. Preparing Executable Rollback Mechanisms

A rollback plan must go beyond "revert deployment."

### 13.1. Components of a Rollback Plan

- Verified prior artifact/container image version.
- Corresponding release ID and commit/config revisions.
- Method to shift traffic or restore replica sets.
- Feature flag/config revisions to restore.
- Schema, migration, and event contract compatibility.
- Handling of in-flight requests, sessions, and queues.
- Stop conditions during rollback itself.
- Authorized triggers and executors.
- Expected duration and completion verification criteria.
- Forward-fix/compensation path if rollback is unsafe.

### 13.2. Testing Rollback Before Production

In an appropriate environment, rehearse:

1. Deploy the new version and generate representative traffic.
2. Trigger rollback conditions in a controlled manner.
3. Route traffic back to the prior version.
4. Verify readiness, success rate, latency, and dependencies.
5. Inspect data written during the canary window.
6. Inspect queues, events, and background workers.
7. Measure actual rollback duration.
8. Confirm dashboards and audit logs reflect the right release.

Rollback tests must verify post-rollback behavior, not merely that the deployment controller reports success.

### 13.3. Rollback Must Preserve Audit Trails

Record the trigger, timestamp, decision-maker, release ID, action taken, before/after states, and verification outcome. If data correction or compensation occurred, link it to the incident/change record.

## 14. Automating Pause and Rollback

Automation reduces reaction time, yet should only automate reliable signals and safely reversible actions.

### 14.1. When to Auto-Pause

Auto-pausing a rollout is generally safer than auto-rollback because it stops exposure growth without necessarily shifting already-routed traffic. Auto-pause when:

- Progression guardrails breach thresholds.
- Minimum sample size is not reached.
- Mandatory telemetry becomes unavailable.
- Health/readiness or smoke tests fail.
- The deployment controller fails to confirm expected state.

### 14.2. When to Auto-Rollback

Auto-rollback only when:

- Triggers are well-defined with high reliability.
- The release can roll back without data loss or schema incompatibility.
- The prior version is tested and still available.
- Rollback execution will not overload dependencies or trigger reconnect storms.
- Post-rollback verification and escalation on failure exist.
- Auditing and notifications reach accountable owners.

Hard stops for security or correctness may demand urgent action, requiring explicit policies for disabling features, revoking credentials, or rolling back. Never auto-rollback on noisy metrics lacking minimum samples, hysteresis, or proper confirmation.

### 14.3. Preventing Automation Flapping

If metrics oscillate around a threshold, controllers might repeatedly pause/resume or roll back. Apply hysteresis, cooldowns, minimum hold times, and terminal states per release attempt. After a rollback, never automatically redeploy the same artifact without a new decision.

## 15. Building a Decision Matrix

A decision matrix helps on-call responders act consistently under time pressure.

| Situation | Decision | Next Evidence |
|---|---|---|
| All guardrails pass, sufficient samples | Continue | Observe next traffic step |
| Insufficient samples or lagging telemetry | Hold | Wait for data or restore telemetry |
| Soft threshold breached for one window | Pause | Compare stable cohort, baseline, and dependencies |
| Soft threshold breached across multiple windows, clear canary regression | Roll back or mitigate per plan | Verify service recovery |
| Hard business/security invariant breached | Stop immediately, incident + rollback/disable per plan | Assess scope and affected data |
| Dependency failing on both stable and canary | Hold/mitigate dependency | Do not roll back if release is not the cause |
| Rollback incompatible with schema/data | Forward-fix/disable feature/compensation | Verify data state and contracts |
| Rollback fails | Escalate incident | Shift traffic/mitigate per recovery plan |

Decision matrices require a final accountable owner. During an incident, the Incident Commander coordinates; Service Owners and domain owners confirm business risk; on-call executes within granted permissions.

## 16. Example Guardrail Design for a Transactional API

Suppose a release modifies order creation and payment provider calls. The API's SLO is 99.9% success rate over a defined window and p99 latency under 800 ms. A comparable 30-minute baseline for the stable cohort shows 0.2% 5xx and 420 ms p99. These numbers are for illustration only.

### 16.1. Illustrative Guardrails

| Signal | Pause Rollout | Rollback Trigger |
|---|---|---|
| Canary 5xx | Above 1% over 5 min with sufficient samples | Above 2% over 5 min and clearly higher than stable |
| p99 latency | Above 700 ms over 10 min | Above 800 ms over 10 min or sharp spike with timeouts |
| Payment correctness | Any confirmed duplicate/amount mismatch | Hard stop; disable payment path and roll back/mitigate per data plan |
| Provider errors | 429/5xx rise relative to baseline | Pause if provider quota/capacity insufficient; check if release raised call rate |
| DB pool | Sustained pending acquires | Roll back if release causes pool exhaustion impacting SLIs |
| Telemetry | Missing canary metrics in evaluation window | Pause until reliable signals return |

### 16.2. Evaluation Workflow

1. Deploy to an isolated canary and run smoke tests without creating real payments.
2. Open controlled 1% traffic requiring a reliable minimum request count.
3. Evaluate 5xx, p99, payment correctness, provider quotas, and DB pool.
4. If soft thresholds breach, hold at 1% and inspect stable cohort/dependencies.
5. If canary regression is confirmed, roll back or disable feature per compatibility plan.
6. Post-action, confirm new requests succeed, no duplicates occur, and queues do not climb.
7. Advance to 5%, 20%, 50%, and 100% only as each progression gate passes.

A single confirmed payment mismatch acts as a hard stop even while 5xx stays low. This illustrates why guardrails must cover correctness, not only availability and latency.

## 17. Runbook When a Release Breaches Thresholds

Runbooks must tell on-call responders the first action, how to confirm, and how to recover.

Reference sequence:

1. Record release ID, artifact, config revision, canary cohort, and detection timestamp.
2. Confirm metrics/queries, windows, sample size, and telemetry freshness.
3. If a progression gate fails, pause the rollout immediately.
4. Assess user, business, data, and region/tenant impact.
5. Compare canary against stable cohort and dependencies to assess release causality.
6. If a hard stop or regression is confirmed, execute rollback/disable/mitigation per plan and authority.
7. Monitor deployment controller, traffic routing, feature flags, and replica states.
8. Verify SLIs, dependencies, queues, connection pools, and correctness post-action.
9. If rollback is unsafe or fails, trigger forward-fix/incident escalation.
10. Record decision, approver, timestamp, evidence, and action items.
11. Keep the release blocked until reviewed and newly decided.

### 17.1. What Not to Do

- Do not advance rollout merely because a high-level aggregate dashboard stays green.
- Do not alter thresholds mid-incident to turn red statuses green.
- Do not blindly roll back when an external dependency fails across all versions.
- Do not roll back binaries when schemas/events/data are incompatible without a plan.
- Do not silence alerts or synthetic checks without an expiration and owner.
- Do not immediately redeploy the same artifact post-rollback without investigation and approval.
- Do not close incidents before verifying data and user behavior.

## 18. Recording Release Decisions and Evidence

Every continue, hold, abort, or rollback decision requires a record.

Details to store:

- Release ID, artifact digest, commit, and config revision.
- Environment, region, cohort, and traffic share.
- Guardrail name, query/version, threshold, and evaluation window.
- Observed value, sample size, and telemetry timestamp.
- Baseline/control cohort and comparison results.
- Decision, rationale, actor, approver, and timestamp.
- Action executed and outcome.
- Before/after SLIs, impacted data, or workflows.
- Incident/change reference and open action items.

Do not save only dashboard screenshots. Save versioned queries or dashboard links with time ranges and filters so reviewers can reproduce results. If logs contain sensitive data, use secure references and masking.

### 18.1. Release Guardrails YAML Template

~~~yaml
release_guardrails:
  release_id: "[release identifier]"
  service: "[service name]"
  owner: "[service owner]"
  baseline:
    window: "[comparable baseline window]"
    cohort: stable
    evidence: "[dashboard/query reference]"
  progression:
    stages: [1, 5, 20, 50, 100]
    minimum_sample_count: "[approved count per stage]"
    minimum_observation_window: "[approved duration]"
  signals:
    - name: api_error_rate
      type: soft
      pause_threshold: "[approved threshold]"
      rollback_threshold: "[approved threshold]"
      evaluation_window: "[duration]"
      comparison: canary_vs_stable
      owner: "[on-call team]"
    - name: payment_correctness
      type: hard
      trigger: confirmed_invariant_violation
      action: stop_and_mitigate
      owner: "[payment domain owner]"
  actions:
    insufficient_data: pause
    soft_breach: pause_and_investigate
    confirmed_regression: rollback_or_approved_mitigation
  rollback:
    target_release: "[last known good release]"
    schema_compatible: true
    feature_flag_plan: "[flag reference]"
    verification: "[post-rollback checks]"
  decision:
    approver: "[authorized role/person]"
    runbook: "[runbook reference]"
~~~

This template illustrates structure; thresholds, sample counts, windows, and stages must derive from actual SLOs/baselines. Never set `schema_compatible: true` without compatibility tests.

## 19. Linking Release Guardrails to Observability

For guardrails to operate, telemetry must be ready prior to deployment:

- Metrics have clear names, units, labels, and semantics.
- Dashboards separate canary and stable cohorts.
- Queries are reusable across alerts and release controllers.
- Alerts carry owners, severities, notification paths, and runbooks.
- Traces/logs carry safe release IDs or version tags for analysis.
- Synthetic checks validate critical behaviors.
- Telemetry pipelines alert on scrape/export loss.
- Version, config, and feature flags are observable per instance.

Avoid attaching user IDs, request IDs, or free-form strings as metric labels due to high cardinality. Use traces/logs for detailed investigations and aggregated metrics for guardrail evaluation.

### 19.1. Separating Decision Signals and Diagnostic Metrics

Signals deciding whether a release continues must be stable and well-defined. Diagnostic metrics explain root causes. For example, API success rate is a signal; CPU, GC, pool waits, and query latency are diagnostics. Some diagnostics can become hard guardrails if they directly represent safety ceilings such as full disks or database connection saturation.

## 20. Managing Threshold Changes

Thresholds may need updates when traffic, architecture, SLOs, or measurement methods change. Yet editing thresholds mid-incident can mask regressions.

Every threshold change should include:

- Rationale and data proving old thresholds no longer fit.
- Updated baseline/SLO and error budget impact.
- Owner and independent reviewer for high-risk services.
- Alert/query testing against historical data or test environments.
- Version, effective timestamp, and audit record.
- Plan to revert thresholds if changes prove flawed.

During an active release, if a threshold is unsuitable, pause the rollout and record a change decision. Never directly edit queries to silence alerts and continue deploying.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using only CPU/memory as guardrails | Misses business faults and correctness bugs | Use user SLIs and domain invariants |
| Looking only at aggregate metrics | Small canary/cohort errors are hidden | Segment by canary/stable, region, and operation |
| No baseline | Cannot tell if increases are regressions | Collect comparable baselines and version them |
| Computing percentiles on too few samples | False positives or false negatives | Enforce minimum samples and insufficient-data states |
| Ignoring telemetry delay | Decisions made on incomplete data | Record signal freshness and pause on telemetry loss |
| One threshold for every stage | Fails to reflect exposure/risk levels | Separate pre-deploy, progression, and rollback gates |
| Rolling back on every red alert | Causes churn when faults stem from dependencies | Determine scope and release causality |
| Pausing without an owner | Rollout stalls or resumes arbitrarily | Assign owners, decision SLAs, and escalation |
| Rolling back without checking schema/data | Old version is incompatible | Expand-and-contract and rollback rehearsals |
| Automation flapping | Repeated pauses/rollbacks | Hysteresis, cooldowns, and state machines |
| Changing thresholds mid-incident | Masks regressions, loses audit trail | Change control and approvals |
| Skipping post-rollback verification | Controller reports done while users still fail | Post-action SLI, correctness, and dependency checks |

## 22. ORR Checklist for Stop Signals and Rollback Thresholds

Reviewers should confirm:

1. SLIs/SLOs tied to the release and critical behaviors are defined.
2. Baselines are representative with clear sources and measurement windows.
3. Appropriate user, correctness, dependency, capacity, and security signals exist.
4. Hard stops and soft stops are distinguished.
5. Absolute/relative thresholds, evaluation windows, and minimum samples are defined.
6. Burn rate or error budgets are considered where appropriate.
7. Canary/stable cohorts are comparable and dashboards support segmentation.
8. Each progression stage has gates and observation durations.
9. Insufficient data or telemetry failures trigger safe actions.
10. Rollback thresholds specify conditions, scope, and actions.
11. Rollback artifacts/configs/feature flags/schemas are tested for compatibility.
12. Forward-fix/mitigation options exist when rollback is unsafe.
13. Automation includes anti-flapping guards and stores audit trails.
14. Runbooks include owners, decision authority, escalation, and post-action verification.
15. Pause/rollback rehearsal evidence and SLI recovery results exist.

Release-blocking gaps include: missing SLI/correctness signals for critical flows; lacking baselines or reliable telemetry; undefined stop authority; untested or schema/data-incompatible rollbacks; and missing post-action verification. Exceptions require authorized risk acceptance, mitigations, and expiration dates.

When stop signals and rollback thresholds are grounded in SLOs, baselines, and business risk, teams make consistent decisions when releases show signs of degradation. Guardrails bound exposure, protect users, shorten reaction times, and provide clear ORR evidence before a service enters production.
