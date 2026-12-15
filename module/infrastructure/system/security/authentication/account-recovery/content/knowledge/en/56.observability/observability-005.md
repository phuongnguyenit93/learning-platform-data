# Recovery alert thresholds

## 1. What action should a recovery alert threshold lead to?

An alert threshold is a condition that turns an observability signal into work requiring attention. For password, MFA, passkey, or authentication-device recovery, the goal is to detect when legitimate users are being blocked, when the recovery flow shows signs of abuse, or when a safety invariant has been violated.

A number such as "over 100 errors per minute" is not enough to form a good rule. You must know:

- Which errors are being counted?
- What is the total request volume?
- How long has the signal persisted?
- How many users or recovery steps are affected?
- What must the alert recipient do?
- Is the measured data complete and trustworthy?

For instance, many invalid tokens may indicate a recovery enumeration campaign, while many timeouts in the verification service may indicate an infrastructure outage. Those two situations require different responders and different actions.

Numbers, windows, and thresholds in this article are hypothetical examples to illustrate design principles. They are not default configurations applicable to every product.

## 2. Classify signals before choosing thresholds

| Category | Examples | Alerting objective |
| --- | --- | --- |
| Operational reliability | Timeouts, dependency failures, queue backlogs | Restore service availability |
| Recovery experience | Excessive wait times, rising abandonment rate | Identify friction for legitimate users |
| Abuse | High code-guessing volume, distributed requests, bulk notifications | Investigate and enforce anti-abuse policy |
| Safety invariants | Evidence of a single-use grant accepted repeatedly | High-priority security incident response |
| Observability quality | Missing metrics, delayed audit logs, collector failures | Restore ability to evaluate system state |

Do not lump everything into "recovery failed." A policy-compliant denial is expected system behavior, even though the requester did not achieve their goal.

Conversely, an unusual spike in denial rate can still indicate a buggy policy or a malfunctioning verification component. Track it with dedicated metrics, segmented and contextualized.

A "session revocation requested" event also does not substitute for a "revocation effective per contract" signal. Thresholds must reflect the exact state that must be guaranteed.

## 3. Define measurements and denominators

### 3.1. Measurement units must be explicit

Recovery can be measured at the HTTP request, verification attempt, logical operation, or full request level. These levels are not interchangeable.

```text
HTTP request         = one API call
verification attempt = one try at a verification step
logical operation    = one operation that may be retried
recovery request     = the entire recovery record
```

A logical operation retried three times is not necessarily three failing users. When measuring infrastructure load, all three calls may need counting. When measuring failed business operations, deduplicate according to the operation's rules.

Deduplication identifiers can be handled internally; there is no need to turn every operation ID into a metric label.

### 3.2. Separate technical errors from valid denials

Example SLI for a decision-handling API:

```text
technical_error_ratio =
    executions failing the technical contract
    / total executions within SLI scope
```

Scope and contract must be defined beforehand. A denial returned properly and on time can be a technically good execution.

If a timeout leaves the business outcome unknown, the execution may still violate the API's latency contract. That does not allow recording the business outcome as failed when external side effects may already have occurred.

Do not exclude executions with unidentified accounts or hard-to-classify errors from the denominator just to make ratios look nicer. For public endpoints, a separate SLI may be needed for safely serving uniform responses.

### 3.3. Conversion requires cohorts, not dividing two arbitrary counters

The following formula easily misleads:

```text
recoveries completed in 5 minutes
/ recoveries started in the same 5 minutes
```

Requests just completed may have started earlier, while new requests may require longer approval waits. That ratio is not the conversion rate of the same group.

To analyze completion, track cohorts by start time, recovery type, and sufficient observation duration. Separate valid pending requests from requests past their expected deadline.

Do not use conversion as the sole reliability indicator. A bot wave generating fake requests can make conversion drop sharply even while legitimate users are served normally.

## 4. Combine rates, volumes, and impact

Suppose two regions report these figures:

| Region | Measured executions | Technical errors | Ratio |
| --- | ---: | ---: | ---: |
| A | 10,000 | 200 | 2% |
| B | 2 | 1 | 50% |

Region B has a high ratio but very few samples. Region A has a lower ratio yet impacts many operations.

An operational rule typically needs to combine:

- Error ratio exceeding threshold.
- Minimum sample count to interpret the ratio.
- Absolute impact count or wait time.
- Impact scope and severity.

Minimum sample thresholds reduce ratio alerts triggered by a handful of samples, but can miss outages in low-traffic flows. Supplement with signals such as controlled availability probes, overdue work age, or sustained dependency errors.

Do not apply a "must have many samples" requirement to every safety invariant. A confirmed violation may require immediate handling, even if it happens only once.

### Do not average arbitrary ratios

System-wide error ratio must divide total errors by total corresponding executions. Averaging 2% and 50% misrepresents the data in the table.

However, a system-wide ratio can also mask a small region experiencing a total outage. Maintain both global views and meaningful breakdowns.

## 5. Choose windows based on rate of change

Short windows detect fast but are noisy. Long windows are steadier but react slowly.

One way to structure them:

| Window | Role |
| --- | --- |
| Short | Confirms the issue is still ongoing |
| Longer | Confirms the issue has sufficient persistence or accumulation |
| Historical baseline | Compares across hours, days, or operational cycles |

Hypothetical example: alert when technical error ratio exceeds 5% in both a 5-minute window and a 30-minute window, provided each window meets the configured minimum samples.

Dual-window conditions avoid firing on brief spikes that already ended or staying high due to a long average after recovery. They can also slow detection of a brand-new outage; hence a dedicated fast-detection branch is needed when impact is severe.

Do not pick windows out of habit. User tolerance, metric ingestion lag, and impact growth rate must determine appropriate windows.

For manual approval steps with intentional wait periods, do not alert simply because a request has not finished in a few minutes. Measure overdue time relative to when that step was actually due to be processed.

## 6. Use error budgets to tie alerts to service objectives

Suppose an illustrative SLO permits 99.5% of in-scope executions to meet the contract over the measurement period.

```text
allowed_bad_ratio = 1 - 0.995 = 0.005

burn_rate =
    observed_bad_ratio
    / allowed_bad_ratio
```

If the observed bad ratio is 5%:

```text
burn_rate = 0.05 / 0.005 = 10
```

The system is consuming its error budget per unit of traffic at 10 times the sustainable average rate.

Do not interpret this number as an exact time to budget exhaustion without knowing remaining budget and future traffic. If traffic changes, consumption rate over time changes too.

Two branches can be built:

- A fast branch for very high burn rates and ongoing impact.
- A slow branch for smaller yet prolonged degradation.

Reliability SLOs do not grant permission to violate safety invariants. Never allow token reuse or skip risk checks merely because error budget remains.

## 7. Thresholds for latency and backlog

### 7.1. Percentiles need sufficient data and exact scope

P95 or p99 can highlight tail latency, but you must know where measurement starts and ends.

For example:

```text
challenge_issue_latency =
    time from intake of an eligible request
    until the challenge is durably stored per contract
```

This metric does not mean the time until the user receives an email.

Do not average per-instance p95 values and call it the system-wide p95. If aggregated percentiles are needed, use aggregatable distribution data with compatible bucket boundaries.

When samples are sparse, also watch threshold-exceedance counts, timeouts, and actual impact. A single percentile cannot explain every situation.

### 7.2. Measure overdue age instead of existence age

A request waiting out a policy-mandated protection delay is not a failure backlog. A job that is past due yet unprocessed is the signal requiring attention.

```text
overdue_age = max(0, now - expected_processing_due_at)
```

Track overdue job count, maximum overdue age, and processing throughput versus arrival rate.

Do not measure queue depth alone. A short queue can still hold a critical safety effect stuck for a long time, such as revoking a temporary recovery grant.

For effects required before completion, unconfirmed states lasting too long must trigger alerts per that effect's contract without waiting for the module-wide success rate to drop noticeably.

## 8. Thresholds for recovery abuse

A rise in failed traffic can come from bots, user input mistakes, UI changes, or dependency errors. A single signal usually only warrants suspicion.

Combine signals such as:

| Signal | Context to add |
| --- | --- |
| High recovery request volume | Account, tenant, origin, and dispersion |
| Many rejected verification codes | Challenge type, valid retry counts, and challenge age |
| Many accounts targeted | Source relationships, devices, and campaign patterns |
| Frequent challenge resends | Actual sends, delivery channels, and applied limits |
| Rising risk denial rate | Policy version, cohort, and impact on legitimate users |
| Unusual post-recovery credential changes | Verification chain, approvals, and authoritative outcomes |

Do not assume every request from the same IP belongs to one person. Shared networks can generate high legitimate traffic, while campaigns can distribute across many sources.

Per-account counters can reside in protected detection or anti-abuse systems. It is not necessary to export every account as a label in the general metrics store.

Abuse alerts and rate-limiting mechanisms serve different roles. Rate limits enforce policies automatically; alerts detect patterns bypassing local limits or causing unintended impact.

Crossing an alert threshold does not authorize disabling MFA, removing cooldowns, or granting extra recovery privileges. Automated responses must be explicitly designed parts of policy.

## 9. Thresholds for safety invariants

Some things must not wait for a high rate before triggering action:

- Evidence that a single-use grant produced multiple policy-violating accepted effects.
- A confirmed recovery action crossing tenant or principal boundaries.
- A credential modified when mandatory approval conditions were not met.
- Recovery marked complete while a mandatory safety effect is confirmed unsatisfied.
- Authentication secrets appearing in an unauthorized observability channel.

Distinguish suspicious events from confirmed violations.

Two successful HTTP responses for the same operation ID may be a retry returning an idempotent result. Two valid token checks also do not prove the token produced two effects. Detection sources must reconcile against authoritative state transitions and effects.

A conceptual rule:

```text
If at least one new confirmed violation exists,
create a security alert with data-minimized evidence references.
```

Event ingestion must deduplicate. Do not generate hundreds of alerts simply because the same event was re-transported.

If suspicion rests on incomplete data, the alert must state its confidence level and reconciliation steps. Never declare "account takeover occurred" based solely on timestamp skew.

An absence of violation events also does not prove the system is safe if the detection source is down. Observability quality therefore needs its own thresholds.

## 10. Thresholds for telemetry health

Missing data does not equal zero.

```text
error_count = 0 with an active source
```

differs from:

```text
error_count not received because the collector stopped
```

Track signals such as:

- Age of the newest metric sample.
- Status of collectors or metric export paths.
- Lag from source event to audit store.
- Outbox backlog and failed forwarding events.
- Discrepancy between source events and ingested events where reconciliation exists.

Low-traffic flows may produce no business events for extended periods. Do not use "no new recoveries" as proof of broken telemetry. Independent health signals or mechanisms distinguishing zero traffic from zero data are needed.

If an alert is firing and the metric disappears, do not automatically mark it resolved. Transition to a missing-data state or fire a telemetry-health alert per policy.

Missing data represents uncertainty that must be surfaced explicitly, especially when evaluating revocation effectiveness or detecting recovery grant reuse.

## 11. Segmentation and cardinality limits

Global thresholds easily hide failures in one region, one provider, or one recovery type.

Useful segmentation dimensions may include:

```text
environment
region
recovery_type
step
dependency_class
provider
outcome_category
```

Value sets must be controlled. Never use tokens, emails, phone numbers, recovery IDs, session IDs, or free-form error messages as metric labels.

For tenants, weigh cost and access control. Service tiers or an explicitly managed tenant set may be used in an appropriate system instead of automatically generating unbounded time series for every ID.

A segmented metric is meaningful only if its denominator belongs to the same segment. Do not divide one provider's errors by total requests across all providers and interpret it as that provider's error rate.

Keep both an aggregate view and critical slices. Neither rely solely on system-wide averages nor create a separate alert for every possible label combination.

## 12. Example operational alert rule

The following example is conceptual configuration, not the syntax of a specific monitoring product:

```yaml
rule: recovery_step_technical_errors
signal_scope:
  unit: measured_step_execution
  excludes:
    - expected_policy_denial
    - expected_invalid_challenge_rejection

fire_when:
  short_window:
    duration: 5m
    minimum_samples: 30
    technical_error_ratio_at_least: 0.05
  long_window:
    duration: 30m
    minimum_samples: 200
    technical_error_ratio_at_least: 0.05
  combine_windows: AND
  condition_persists_for: 2m

clear_when:
  both_window_error_ratios_below: 0.02
  valid_observation_persists_for: 5m
  telemetry_required: true

routing:
  owner: recovery_service_oncall
  group_by:
    - environment
    - region
    - step
  runbook: recovery_step_dependency_degradation
```

Exclusions apply only when those outcomes are strictly classified per the measurement contract. Never label unknown errors as "policy denial" to suppress alerts.

Suppose the same step reports:

| Window | Total samples | Technical errors | Ratio |
| --- | ---: | ---: | ---: |
| 5 minutes | 100 | 8 | 8% |
| 30 minutes | 1,000 | 60 | 6% |

Both windows exceed the threshold and meet minimum samples. If the condition persists for the configured hold duration, the rule transitions to firing.

With the hypothetical 99.5% SLO earlier, the corresponding burn rates are 16 and 12. Final priority, however, still depends on impact and how operations teams apply SLOs.

With only two samples and one error, this ratio rule does not qualify. Low-traffic branches, availability probes, or overdue-work signals must fill that detection gap.

If a fresh outage spikes the short window while the long window has not yet crossed threshold, the dual rule may not fire yet. That is why an appropriate fast-detection branch is needed rather than assuming one rule covers every scenario.

The clear condition uses a lower threshold than firing to reduce flapping. With a 30-minute long window, clearing may lag behind when errors actually stop; accept or tune that lag deliberately.

If traffic stops or data goes missing, handle it per actual observation state. Never divide by zero, treat a missing ratio as 0%, or auto-confirm recovery.

## 13. Alert severity, grouping, and noise reduction

Numerical thresholds and priority levels are two separate parts.

| Impact level | Potentially appropriate handling |
| --- | --- |
| Confirmed safety invariant violation | Route immediately to security incident response role |
| Broad outage or very fast error budget burn | Page the responsible on-call team |
| Prolonged degradation with lower impact | Create remediation work at defined urgency |
| Trend shift without clear impact yet | Monitor or include in periodic review |

Exact severity names and routing paths are defined by the organization. What must be avoided is turning every signal into an urgent page.

Group alerts from the same incident along stable dimensions such as environment, region, step, and dependency. Retain impact metadata so responders know which flows are affected.

Cooldowns or deduplication only control notification delivery. They must not drop new data or prevent a higher impact level from escalating.

When a shared dependency fails, symptom notifications can be grouped or suppressed to avoid a storm of pages. However, never mask an independent safety violation simply because an infrastructure incident is underway.

Hysteresis, hold times, and recovery conditions reduce flapping. Do not solve alert noise by raising every threshold until no alerts fire.

## 14. Every alert needs enough context to act

An alert notification should contain:

- Which condition is breached and over which window.
- Current value, denominator, and known impact scope.
- Affected segment and observation start time.
- Data freshness, gaps, or confidence level.
- Dashboard, data-minimized event references, and corresponding runbook.
- Owner and first action to take.

Hypothetical notification example:

```text
Recovery: rising technical errors at MFA verification step, region R1.

5m: 8/100 executions, 8%.
30m: 60/1,000 executions, 6%.
Observations are fresh.
Valid challenge rejections are excluded from technical error counts.

First action:
check verification dependency health and recent deployment changes.
Keep verification requirements and recovery policy unchanged.
```

Runbooks should instruct verifying the measurement source, impact scope, and dependencies before selecting authorized mitigations.

Do not place tokens, full email addresses, or identity evidence in notifications sent to broad operational channels. Investigation references must also be access-controlled.

Do not automatically relax verification policies just because success rate drops. A surge in denials may prove controls are properly blocking abuse.

## 15. Calibrate thresholds using historical data

Threshold selection should rest on data distributions, target incident types, and the cost of false positives versus false negatives.

A calibration process may include:

1. Defining the incident and action the rule must support.
2. Reviewing data across traffic cycles, quiet days, and load surges.
3. Comparing known incident intervals against when the rule would have detected them.
4. Reviewing threshold crossings that had no actionable impact.
5. Tuning windows, segmentation, minimum samples, and clear conditions.
6. Running the rule in observation-only mode with an owner before enabling on-call paging.
7. Recording version, change rationale, and effective timestamp.

Baseline-adaptive thresholds can help with seasonal traffic. However, baselines can be poisoned by a prolonged abuse campaign or an unflagged incident.

Do not let systems auto-learn that high token failures or slow revocations are the "new normal." Safety invariants and hard bounds must be managed separately.

After changing recovery flows, policies, or providers, re-verify measurement semantics. Never assume old thresholds remain valid merely because metric names did not change.

## 16. Scenarios to distinguish

| Scenario | Interpretation and observation direction |
| --- | --- |
| Invalid tokens rise, technical errors stay flat | Inspect abuse signals; do not assume service outage |
| Timeouts rise on one provider | Check dependency and impact on that exact segment |
| Denials rise after a policy change | Compare cohorts and versions; do not mix with timeouts |
| Only a few requests per day | Do not rely solely on ratios; add overdue latency and availability checks |
| Audit stops receiving new events | Check transport pipeline health before concluding zero activity |
| Multiple success responses for same operation | Reconcile idempotency and committed effects before alerting on reuse |
| Session revocation requested yet ack overdue | Alert on pending effect per contract; do not record as revoked |
| Alert clears and fires repeatedly | Revisit hysteresis, windows, and clear conditions |

A good alerting system is not one with the most rules or pages. It must detect actionable impact, interpret data accurately, and guide actions that protect account recovery availability while preserving safety invariants.
