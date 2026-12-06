# Reviewing Outcomes, Improving Rules, and Finalizing the Strategy Dossier

An alerting strategy is not finished once rules are created or dashboards turn green. You must prove alerts detect the right conditions, reach the right people early enough to act, avoid excessive noise, and have tested response instructions. After each rollout or incident, operations must review evidence, identify gaps, make controlled improvements, and update documentation so others understand why the system is designed as it is.

This practice lab simulates an end-to-end review cycle. Learners will gather operational data, score alert quality, analyze weak rules, prioritize changes, test before release, measure post-change effectiveness, and finalize the alerting strategy dossier. The goal is to establish a repeatable, evidence-backed process with clear accountability.

## Practice Objectives

After this lesson, learners will be able to:

- Build a baseline from alert history, incidents, SLOs, notification delivery, and on-call feedback.
- Evaluate alerts across detection capability, actionability, routing, noise, and coverage.
- Distinguish false positives, duplicates, symptom alerts, missing detections, and delivery failures.
- Decide which rules to keep, tune, merge, replace, or retire.
- Prioritize improvements using user impact, risk, and operational cost.
- Test changes using sample data, replay, staging, and drills.
- Compare before/after results without equating fewer notifications with higher quality.
- Finalize a strategy dossier with scope, owners, SLOs, rule inventory, routing, runbooks, test evidence, exceptions, and review cadence.

## 1. Deliverables

By the end of the lab, the team should produce five outputs:

1. **Review scorecard:** metrics and assessments across every alert quality dimension.
2. **Improvement backlog:** list of issues, priorities, owners, actions, and due dates.
3. **Rule change record:** rule/route/template modifications, rationale, tests, and rollback plan.
4. **Evidence report:** test outcomes, before/after comparison, and residual risks.
5. **Alerting strategy dossier:** current strategy document complete enough for operations, audits, and ongoing improvement.

Never mark items "passing" simply because sections are filled out. Every major conclusion must cite evidence or explicitly note assumptions/unmeasured gaps.

## 2. Preparing Scope and Input Data

Before evaluating, define the review scope:

- Service, environment, region/cluster, and workload groups.
- Observation window, such as the last 30 days or one release cycle.
- Service criticality tier and associated SLOs.
- Rules, notification policies, receivers/contact points, and runbooks in scope.
- Incidents and major changes occurring during that period.
- Owning teams and on-call responders participating in the review.

Collect data from appropriate sources:

| Source | Evidence to pull | Key question |
|---|---|---|
| Prometheus/Grafana alert history | Firing, pending, resolved, No Data, Error, duration | Did rules detect accurately and on time? |
| Alertmanager/Grafana notifications | Groups, receivers, delivery success/failure, retries | Did notifications reach the right destinations? |
| Incident/ticket system | Severity, acknowledge, mitigation, restore, closure | Did alerts drive action and resolution? |
| SLI/SLO dashboards | Error budget, burn rate, availability, latency | Did alerts track user impact closely? |
| Runbooks and service catalog | Owners, dependencies, escalation, procedures | Did recipients have enough context to act? |
| Test/CI reports | Rule tests, route tests, canaries, receiver tests | Was behavior verified before release? |
| Change/deploy history | Releases, config, threshold, route changes | Which change preceded an issue? |

Standardize timezones and time definitions before computing metrics. For example, `notification_sent_at`, `acknowledged_at`, and `incident_created_at` are distinct timestamps; never mix them when calculating MTTA or detection delay.

## 3. Building a Comparable Baseline

A baseline must reflect both normal operations and meaningful events. Choose a window long enough to cover traffic cycles, batch schedules, holidays, or routine deployments. Relying on a single quiet day skews conclusions on noise and capacity.

At a minimum, collect statistics on:

- Alert instance counts by `alertname`, service, severity, and failure domain.
- Notification groups, delivery attempts, retries, and delivery failures per receiver.
- Valid incidents, non-actionable incidents, and duplicate incidents.
- Time from condition onset to alert firing, notification reaching receiver, and on-call acknowledgement.
- Counts of alert flapping, No Data, Error, and alerts lacking owners/runbooks.
- Incidents of SLO burn or user impact occurring without a corresponding alert.
- Rule/route/receiver test pass rates and count of untested rules.

Document every metric definition. For instance, "notification count" might count notification groups, actual delivery attempts, or retries; these three numbers are not equivalent. A baseline is meaningful only when numerators, denominators, windows, and exclusions are explicitly defined.

## 4. Alert Quality Scorecard

Evaluate each rule or rule group along these dimensions:

| Dimension | Question | Suggested evidence |
|---|---|---|
| Detection coverage | Are critical failure modes detected? | Incident replay, failure-mode matrix, SLO events |
| Detection delay | Do alerts fire early enough? | Event timelines, evaluation intervals, `for`, burn-rate windows |
| Actionability | Do recipients know the next step? | Runbooks, owners, on-call feedback, incident notes |
| Routing | Right team and right severity? | Labels, route tests, contact points, delivery records |
| Noise | False positives, duplicates, flapping, or symptom spam? | Alert history, grouping, inhibition, incident correlation |
| Data quality | Fresh metrics, sufficient samples, accurate semantics? | Scrape health, No Data/Error, watermarks, sample counts |
| Security | Payloads free of PII/secrets with safe links? | Rule/template scans, canary tests, access reviews |
| Maintainability | Rules have owners, descriptions, tests, and review cadence? | Rule inventory, Git history, CI results |

Score each dimension on a 0–3 scale:

| Score | Meaning |
|---|---|
| 0 | Missing or non-functional; no evidence |
| 1 | Configured but unverified or has significant defects |
| 2 | Functional and tested; minor gaps with assigned owners |
| 3 | Operational evidence, clear owner, meets targets, and reviewed regularly |

Never average scores to hide a critical flaw. A rule with a high total score that misses a tier-1 service outage still fails. Use the scorecard to surface issues; release decisions must enforce mandatory criteria per tier and SLO.

## 5. Classifying Identified Issues

When reviewing alert history and incidents, categorize each case:

| Category | Pragmatic definition | Example |
|---|---|---|
| True positive, actionable | Alert accurate and drove useful action | Error budget burn rose, on-call mitigated failure |
| True positive, non-actionable | Symptom accurate but requires no separate action | Multiple pod alerts during a single node failure |
| False positive | Alert fired without an incident needing response | High error ratio due to tiny denominator |
| Duplicate | Multiple alerts/notifications for one incident and action | Service latency and multiple pod latencies paging the same team |
| Flapping | Same alert oscillating repeatedly around threshold | CPU alert firing/resolving every few minutes |
| Missing detection | Impact or failure mode occurred without a fitting alert | Queue age breached deadline while only depth was tracked |
| Misrouted | Alert accurate but hit wrong team, channel, or severity | Production page sent to staging channel |
| Delivery failure | Alert active but notification failed delivery | Webhook returned 429, credential expired |
| Stale/irrelevant | Notification arrived late or is no longer actionable | Stale firing sent after incident already resolved |
| Data/telemetry failure | Health indeterminate due to metric/query/target failure | Missing series misread as Normal |

Classification prevents wrong fixes. False positives require fixing logic/thresholds; duplicates require checking grouping/inhibition; misroutes require fixing labels/routes; delivery failures require fixing receivers/queues; missing detections require adding signals or test coverage.

## 6. Evaluating Coverage by Failure Mode and SLO

Do not measure coverage by rule count. A hundred rules can still miss one critical failure mode. Build a matrix mapped to service journeys and impact:

| Failure mode | Observed signal | Affected SLI/SLO | Current alert | Gap |
|---|---|---|---|---|
| Elevated request errors | Error ratio, success rate | Availability/success | `Checkout5xxHigh` | Missing traffic floor or endpoint breakdown |
| Slow requests | p95/p99, timeouts | Latency | `CheckoutLatencyHigh` | Not tied to traffic and SLO burn |
| Dependency unavailable | Timeouts, connection errors | Availability | `PaymentDependencyDown` | Unclear owner/fallback |
| Slow queue processing | Oldest age, lag, throughput | Freshness/completion | `OrderQueueBacklog` | Tracks depth only, not deadline |
| Incomplete batch job | Last success, checkpoint, watermark | Data freshness | `ReconciliationStale` | Fails to distinguish empty runs from missing inputs |
| Resource saturation | Throttling, pressure, OOM | Latency/availability | `NodeCpuHigh` | Utilization misses throttled pods |
| Telemetry loss | Scrape, heartbeat, query error | Observability | `TargetMissing` | Fails to distinguish No Data from service down |

Add failure modes matching your service's real architecture. For each row, record metric source, calculation, threshold, window, owner, runbook, and tests. If no alert exists, log a prioritized gap rather than inventing rules merely to fill the table.

### 6.1. Distinguishing Impact Alerts from Cause Alerts

Impact alerts answer "are users or SLOs affected?" Cause alerts help answer "which component might be causing the impact?" Both are useful, though they need not share the same severity.

- Broad SLO burn or error ratio alerts can page the service-owning team.
- Node CPU, disk, or dependency alerts can be warnings if no user impact exists and headroom remains.
- Repeated OOMs, queue age approaching deadlines, or short disk time-to-full may require paging before SLIs visibly degrade.
- Telemetry alerts must route to observability owners if service health cannot be assessed.

Document each rule's role in the dossier so reviewers do not confuse diagnostic alerts with alerts meant to wake on-call.

## 7. Measuring Noise and Actionability

No single metric captures noise. Use a suite of metrics:

| Metric | Suggested calculation | Caveats |
|---|---|---|
| Duplicate notification ratio | Notifications identified as duplicates / total notifications | Requires defining shared incident, fingerprint, and action |
| Non-actionable page ratio | Pages leading to no action / total reviewed pages | Must be classified by responders, not inferred from severity |
| Flapping rate | Alerts with multiple state transitions in window / tracked alerts | Define transition count and window |
| Delivery failure rate | Failed delivery attempts / total attempts | Separate retries from permanent failures |
| Missing detection count | Impacting incidents lacking alerts / reviewed incidents | Based on postmortems and incident timelines |
| Runbook coverage | Critical alerts with valid runbooks / total critical alerts | Link existence does not prove usefulness |
| Ownership coverage | Alerts with primary and backup owners / total active alerts | Owners must remain active |

For example, over 30 days there were 120 page notifications. Review shows 24 were duplicates of other incidents and 12 required no distinct action. Calculate:

\[
\text{Duplicate ratio} = \frac{24}{120} = 20\%
\]

\[
\text{Non-actionable ratio} = \frac{12}{120} = 10\%
\]

These sets can overlap. Never sum them into 30% noise without deduplicating first. Document classification rules and link back to reviewed incidents.

## 8. Evaluating SLOs and Alert Timing

For SLO-backed services, check whether alerts react according to error budget burn and remaining time. Static thresholds may become unsuitable as traffic or criticality shifts.

The review must answer:

- Do SLIs accurately reflect critical user journeys?
- Are SLO targets and compliance windows documented?
- Do alerts use multi-window/multi-burn-rate or simple thresholds? Why?
- Are alerts fast enough for on-call mitigation before excessive budget burn?
- Does low load cause volatile ratios and false pages?
- Does an exhausted error budget trigger appropriate governance actions?

For example, a service with a 99.9% 30-day availability SLO. Reviews look beyond instantaneous ratios to short- and long-window burn rates, valid request volumes, impacted regions, and response times. If budget burns fast over 5 minutes while the long window barely shifts, multi-window alerts can catch issues sooner than daily thresholds.

Never copy thresholds between services merely because they share a framework. Keep reusable rule templates, but tune targets, traffic floors, windows, and severities to each service contract.

## 9. Reviewing Labels, Naming, Grouping, and Inhibition

For every alert, verify:

- Alert names clearly describe the signal or impact without embedding people's names or volatile values.
- Labels include `service`, `environment`, `team`, `severity`, and needed failure domains.
- No request IDs, emails, tokens, raw URLs, or high-cardinality data exist in labels.
- Grouping batches at the actionable scope without mixing independent regions/clusters.
- Inhibition has clear causal relationships and `equal` across proper labels.
- Route ordering, matchers, and `continue` flags are intentional.
- Warning, page, ticket, and telemetry alerts reach the right receivers.
- Repeat intervals, acknowledgements, and escalations prevent unworked alerts from being forgotten.

Example route review:

```yaml
route:
  receiver: default
  group_by: [alertname, service, environment, cluster, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: primary-oncall
    - matchers:
        - severity="warning"
      receiver: team-triage
```

This is purely a structural review example; actual timers and receivers must align with live policies. Test routes using representative label sets, including alerts lacking `team`, varying regions, and invalid severities.

## 10. Reviewing Runbooks and Actionability

Every critical alert must clearly designate recipients and first actions. Audit runbooks against these questions:

1. Can the runbook be opened directly from the notification?
2. Does content match the current service version and environment?
3. Do metrics/thresholds in the runbook match the active rule?
4. Are verification steps required before altering production?
5. Are there diagnostic branches by region, endpoint, release, dependency, or data freshness?
6. Does it distinguish mitigation from root-cause fixes?
7. Are owners, escalation paths, required permissions, and rollback criteria stated?
8. Are recovery criteria and incident closure conditions explicit?

Have an on-call responder who did not author the runbook run a tabletop or drill. If they must ask the author which dashboard to open or which action is safe, the runbook is incomplete.

## 11. Reviewing Telemetry, Data Freshness, and Self-Observability of Alerts

Alerts are only as reliable as their input data. For each rule, verify:

- Are metrics scraped or queried successfully?
- Are disappearing series detected?
- Do No Data, stale samples, and query Errors have explicit semantics?
- Are counter resets, low traffic, and sample counts handled?
- Do background jobs track last-success, progress, checkpoints, or watermarks?
- Do resource alerts evaluate saturation/pressure alongside utilization?
- Are rule evaluation delays and notification deliveries monitored separately?

A strong strategy also monitors the alerting path itself: rule evaluation, alert states, Alertmanager/Grafana notification pipelines, queue depth, oldest age, receiver failures, and end-to-end canaries. Otherwise, teams may miss outages of the alerting system itself.

## 12. Prioritizing Improvements by Impact and Risk

Do not modify every rule at once. Rank the backlog using four factors:

- **Impact:** severity of effect on users, SLOs, data, or operational commitments.
- **Likelihood:** probability of failure occurring or recurring.
- **Detection gap:** degree of missing alerting or current detection delay.
- **Effort/risk:** cost, complexity, and risk of changes creating blind spots.

A simple prioritization matrix:

| Priority | Condition | Action |
|---|---|---|
| P0 | Critical alert missing, misrouted, or leaking secrets/PII | Fix immediately via incident/change process |
| P1 | Critical SLO failure mode undetected or pages delayed | Prioritize in next cycle |
| P2 | High noise/duplicates, missing runbooks, unclear owners | Add to backlog with owner and deadline |
| P3 | Description, dashboard, or formatting polish without affecting detection | Bundle into maintenance work |

If using numeric scoring, document the formula and rationale. Never let an automated composite score override priority when security risks or severe detection gaps exist.

## 13. Choosing Actions: Keep, Tune, Merge, Replace, or Retire

Every rule in the inventory requires an explicit decision:

| Decision | When to apply | Required evidence |
|---|---|---|
| Keep | Rule detects accurately, clear action, meets SLO | Tests, owner, runbook, and operational history |
| Tune | Threshold, `for`, window, labels, or severity miscalibrated | Baseline, replay, and boundary tests |
| Merge/group | Multiple rules duplicate same failure domain/action | Incident correlation and route/grouping tests |
| Replace | Current signal fails to reflect impact or semantics are outdated | Failure-mode gap, new metric, and parity tests |
| Retire | Workload/owner gone or superseded by better coverage | Dependency check, consumer sign-off, and rollback window |

Never retire an alert solely because it has not fired in 30 days. It may guard a rare but catastrophic failure mode. Inspect criticality, architecture, incident history, test/fault injection results, and substitute signals.

## 14. Controlled Rule Changes

Every change needs a verifiable goal. "Reduce notifications" is too vague; a better goal is "group `PodNotReady` alerts on the same node into one notification while preserving `NodeUnavailable` and keeping regions independent."

Recommended workflow:

1. Document the issue and current evidence.
2. State the hypothesis explaining why the rule/route underperforms.
3. Define desired behavior before editing.
4. Select the smallest change addressing the root cause.
5. Write tests for firing, resolve, threshold boundaries, missing data, and labels/routing.
6. Validate syntax using `promtool check rules` or equivalent tooling.
7. Test routes via `amtool` or Grafana policy preview/test.
8. Run staging, replay, or shadow notifications.
9. Roll out incrementally while tracking alert coverage/delivery.
10. Roll back if critical alerts are missed, delayed, or misrouted.

Never alter expected test assertions just to make CI green without validating business intent. Retain diffs, reviewers, deployment timestamps, and post-change metrics.

## 15. Measuring Post-Improvement Effectiveness

Compare using identical definitions and comparable windows. If no similar incidents occur post-change, use replay or fault injection to verify detection coverage; never conclude a new rule is better simply because notifications stopped.

Comparison dimensions:

| Metric | Before | After | Pass criteria |
|---|---:|---:|---|
| Valid actionable pages | Baseline | Re-measured | No unintended drop |
| Duplicate notification ratio | Baseline | Re-measured | Reduced per target |
| Non-actionable page ratio | Baseline | Re-measured | Reduced, with classification and review sample |
| Detection delay | Baseline | Re-measured | Within objective |
| Delivery success | Baseline | Re-measured | Meets defined reliability threshold |
| Queue oldest age | Baseline | Re-measured | Within operational limits |
| Missing detections in replay | Baseline | Re-measured | Zero critical regressions |
| Runbook/owner/test coverage | Baseline | Re-measured | Meets requirements by service tier |

For example, dropping duplicate ratio from 20% to 8% is a 12-percentage-point improvement, or a 60% relative reduction. Report both figures to prevent confusion. If MTTA rises or a failure mode is missed, the change fails even if notification volume dropped.

### 15.1. Interpreting Small Sample Sizes

If few incidents occurred during the post-change window, ratios fluctuate wildly. Record absolute counts, observation windows, and confidence levels. Supplement with test/replay evidence, while clearly separating simulated results from production data.

## 16. Finalizing the Alerting Strategy Dossier

The strategy dossier serves as the reference for owners, reviewers, and on-call responders. It must answer: which services are protected, what targets apply, who owns them, which alerts are active, what data feeds them, where notifications go, how incidents are handled, and what evidence proves the design works.

Minimum sections:

1. **Document control:** title, version, status, review date, author/reviewers, and change reference.
2. **Purpose and scope:** service, environments, regions, workloads, and exclusions.
3. **Service context:** tier, user journeys, dependencies, and service owner.
4. **Objectives:** SLIs/SLOs, error budgets, freshness/latency/availability targets.
5. **Ownership:** primary/backup teams, on-call schedules, escalation, and service catalog links.
6. **Signal inventory:** metrics, units, sources, labels, queries, freshness, and known limitations.
7. **Rule inventory:** alertname, condition, threshold, window, `for`, severity, owner, and runbook.
8. **Grouping/routing:** group keys, routes/policies, receivers, inhibition, and silence/mute policies.
9. **Notification contract:** firing/resolved, retries, acknowledgement, escalation, and delivery evidence.
10. **Security/governance:** data classification, label allowlists, secret handling, RBAC, and retention.
11. **Runbooks:** verification, diagnostic branches, mitigation, escalation, and recovery criteria.
12. **Testing:** rule tests, route tests, receiver/canary tests, replay, and fault injection.
13. **Results:** baseline, scorecard, incident evidence, and recent improvements.
14. **Exceptions and risks:** owned exceptions, rationale, expiry, and compensating controls.
15. **Review cadence:** scheduled reviews, early review triggers, and accountable owners.

## 17. Fillable Dossier Template

Use the template below as a draft. Replace placeholders with verified data; never fabricate numbers or owners. If evidence is missing, mark `TBD` alongside an accountable owner and due date.

```yaml
alerting_strategy:
  document:
    title: "[Service] Alerting Strategy"
    version: "0.1"
    status: draft
    last_reviewed_at: "[UTC timestamp]"
    owner: "[team/service owner]"
    reviewers: []
    change_reference: "[PR/change/ticket]"

  scope:
    service: "[service name]"
    tier: "[tier]"
    environments: [production]
    regions: []
    included_workloads: []
    exclusions: []

  objectives:
    slis: []
    slos: []
    freshness_objectives: []
    response_objectives: []

  ownership:
    primary_team: "[team]"
    backup_team: "[team]"
    on_call_reference: "[schedule link]"
    escalation_reference: "[policy link]"

  signals: []
  rules: []
  routing: []
  inhibition: []
  notification_contract: {}
  security_controls: []
  runbooks: []
  tests: []

  review:
    baseline_window: "[start/end UTC]"
    scorecard: {}
    findings: []
    improvement_items: []
    residual_risks: []

  exceptions: []
  next_review_at: "[UTC timestamp]"
```

This is a reference dossier structure, not a mandatory system YAML schema. Adapt it to your organization's documentation standards and store it in version control. Never store secrets, PII, or tokens inside the dossier.

## 18. Managing Exceptions and Residual Risks

Some rules may fall short of standards due to telemetry limits, dependencies, or platform constraints. Never conceal these gaps.

Every exception needs:

- Exact description of the unmet requirement.
- Impact if that failure mode occurs.
- Reason it cannot be fixed immediately.
- Compensating controls, such as synthetic checks, manual reviews, or dashboard watches.
- Authorized owner accepting the risk.
- Expiration date and re-review date.
- Closure criteria for the exception.

Never allow indefinite exceptions. Upon expiry, close it, renew with approval, or escalate it to a prioritized backlog item.

## 19. Review Cadence and Early Review Triggers

Set review cadence by service tier and rate of change. Example:

| Review type | Suggested cadence | Scope |
|---|---|---|
| Tier-1/critical | Monthly and post-major-incident | SLOs, detection gaps, routing, delivery, runbooks, owners |
| Tier-2 | Quarterly and post-architecture-change | Thresholds, noise, test coverage, dependencies |
| Tier-3/internal | Quarterly or semi-annually | Rule relevance, ownership, stale alerts, cost |
| Post-incident | During post-incident review | Did alerts detect, route, and aid response properly? |
| Post-migration/platform change | Before and after cutover | State parity, labels, notifications, rollback |

Trigger early reviews when a service changes SLOs, adds regions, swaps dependencies, changes on-call rotations, switches datasources, migrates alerting platforms, suffers a data leak, or misses an incident.

## 20. Practical Exercise: Reviewing a Checkout Service

### Context

A checkout service runs in production across two regions. Operations currently maintains these alerts:

| Alert | Current condition | Severity | Issues flagged in review |
|---|---|---|---|
| `Checkout5xxHigh` | Error ratio > 5% over 5m, `for: 2m` | page | Pages during very low traffic |
| `CheckoutP95High` | p95 > 800 ms over 5m | page | Duplicates across instances and lacks endpoint-specific runbooks |
| `CheckoutCpuHigh` | Node CPU utilization > 90% over 10m | page | High node CPU without service impact; pod throttling goes undetected |
| `PaymentProviderTimeout` | Timeout ratio > 3% over 5m | warning | Not routed to payment integration owner |
| `OrderQueueDepthHigh` | Queue depth > 20,000 | warning | Fails to track oldest age or business deadline |
| `CheckoutTargetMissing` | `up == 0` | warning | Misses target series disappearing from discovery |

Over 30 days:

- 120 page notifications occurred; 24 were identified as duplicates and 12 required no distinct action. These two sets may overlap.
- 3 incidents caused SLO impact, yet the first alert arrived over 10 minutes late.
- 2 webhook deliveries failed due to receiver rate limits.
- 1 queue backlog incident breached its deadline even though queue depth remained below threshold.
- 2 alert rules lack `promtool` tests; 3 runbooks have no recent verification.
- No recent review checked No Data/Error behavior following a datasource change.

### Task A — Build Scorecard and Classify Issues

1. Score detection, delay, actionability, routing, noise, data quality, security, and maintainability.
2. Classify issues in the alert table into false positive, duplicate, missing detection, misroute, delivery failure, or telemetry gap.
3. Separate impact alerts from diagnostic/resource alerts.
4. Note missing evidence explicitly instead of guessing.

### Task B — Prioritize Improvements

Propose at least five improvements, each documenting:

- Issue and supporting evidence.
- Current behavior and desired behavior.
- Specific rule/route/template/runbook changes.
- Risk of masking detections or increasing delay.
- Required tests and accountable owner.
- Rollback conditions.

### Task C — Write Tests for Changes

Write minimum test scenarios:

1. High error ratio while traffic is below floor: no page.
2. High error ratio with sufficient traffic: pending then pages on schedule.
3. One region failing, other region healthy: routes/groups do not mix the two failure domains.
4. High node CPU while SLI is healthy: warning/ticket per policy, no utilization-only page.
5. Pod throttling alongside rising latency: impact alert detected.
6. Queue depth below threshold while oldest age breaches deadline: age alert fires.
7. Target series vanishes: telemetry/discovery alert catches it.
8. Webhook returns 429: retry/backoff operates and queue oldest age is monitored.
9. No Data/Error after datasource change: never misclassified as Normal.
10. Firing/resolved notifications: reach expected receivers and update incidents/threads properly.

### Task D — Finalize the Dossier

Populate the Section 17 template with findings from this exercise. Put `TBD` for unverified items with assigned owners and due dates. Create an exception list with expiries and set the next review date.

## 21. Sample Improvement Backlog and Change Record

Sample backlog:

| ID | Issue | Priority | Action | Owner | Done criteria |
|---|---|---|---|---|---|
| ALRT-01 | Error ratio pages on low traffic | P1 | Add traffic floor and boundary tests | Checkout team | Low/high traffic tests pass; zero missed replayed incidents |
| ALRT-02 | P95 alert duplicates by instance | P2 | Standardize labels and group by service/region | SRE | Group test isolates two regions |
| ALRT-03 | Node CPU pages without impact | P2 | Separate capacity warnings from workload saturation alerts | Platform | CPU warning does not page; throttling + latency detected |
| ALRT-04 | Queue age breaches deadline silently | P1 | Add oldest-age SLI/alert | Data/Order team | Past-deadline replay fires on schedule |
| ALRT-05 | Target discovery series loss undetected | P1 | Compare against expected target inventory | Platform | Missing-series test detects single lost target |
| ALRT-06 | Webhook rate limit | P1 | Bounded retries, backoff, jitter, and queue monitoring | Observability | 429 test avoids retry storm; delivery meets target |

Sample change record:

```yaml
change:
  id: ALRT-01
  title: Add traffic floor to checkout error alert
  owner: checkout-team
  reviewer: sre-oncall
  reason: "Low request volume caused unstable error ratio pages."
  before:
    condition: "error_ratio > 0.05"
    for: 2m
  after:
    condition: "error_ratio > 0.05 and request_rate > 1"
    for: 2m
  tests:
    - low_traffic_high_ratio_no_page
    - sustained_high_ratio_with_traffic_pages
    - region_labels_preserved
  rollout: staging_then_canary
  rollback_if:
    - "replayed critical incident is not detected"
    - "detection delay exceeds the agreed objective"
  evidence: "[CI run / replay report / change reference]"
```

Values in this example are exercise assumptions, not recommended thresholds for every service. Specifically, the traffic floor `1` must be calibrated against real throughput and endpoint criticality.

## 22. Practice Acceptance Criteria

The practice lab passes when:

- Baseline and metric definitions are clear enough for others to reproduce.
- Scorecard cites evidence rather than bare scores.
- Issues are classified accurately by root cause.
- Improvement backlog specifies priorities, owners, due dates, and done criteria.
- Each change includes tests for good, bad, and critical boundary cases.
- Noise is never reduced by masking independent alerts or delaying detection beyond objectives.
- Evidence covers routing, receiver delivery, and resolved notifications.
- Strategy dossier includes version, scope, SLOs, ownership, rule inventory, runbooks, tests, security, and exceptions.
- Unknowns are marked `TBD` with owners and due dates.
- Next review date and early review triggers are defined.

## 23. Common Mistakes in Reviewing and Finalizing Dossiers

- **Counting raw notifications only:** failing to separate retries, duplicates, and distinct incidents. Standardize definitions before counting.
- **Reducing pages by lengthening every timer:** can delay detection of real incidents. Test detection delay and SLO burn.
- **Scoring by gut feel:** impossible to compare across teams. Tie every score to logs, tests, incidents, or owner evidence.
- **Assuming zero firing means a good rule:** could indicate missing detections or broken scraping. Replay failure modes.
- **Retiring alerts just because they rarely fire:** risks dropping protection for rare failures. Verify criticality and alternate coverage.
- **Grouping purely by alert name:** different services/regions may need separate handling. Group by failure domain and owner.
- **Dossier only holds current config:** lacks rationale, history, tests, and exceptions. Record decisions and change references.
- **Leaving TBD without an owner:** gaps linger indefinitely. Attach due dates and escalation.
- **Closing improvements when CI passes:** green CI does not prove receivers or on-call workflows work. Add end-to-end tests.
- **Skipping post-migration reviews:** No Data/Error, pending/recovery, and resolved semantics may shift. Run parity tests.

## 24. Dossier Completion Checklist

- [ ] Service scope, tier, environment, regions, and dependencies are clear.
- [ ] SLIs/SLOs, error budgets, and response objectives are documented with measurable definitions.
- [ ] Primary, backup, on-call, and escalation owners are confirmed.
- [ ] Signal inventory covers metrics, units, sources, freshness, and limitations.
- [ ] Rule inventory covers queries, thresholds, windows, `for`, severities, labels, and runbooks.
- [ ] Impact alerts and diagnostic alerts are distinguished.
- [ ] Grouping, inhibition, routing, silence/mute, and repeat policies have tests.
- [ ] Firing/resolved delivery, retries, and receiver health have evidence.
- [ ] No Data, Error, missing series, and stale data semantics are explicit.
- [ ] Security controls cover label allowlists, secret handling, RBAC, and retention.
- [ ] Runbooks include verification, mitigation, escalation, rollback, and recovery criteria.
- [ ] Rule/route/receiver tests are stored alongside config versions.
- [ ] Baseline, scorecard, and improvement backlog have assigned owners.
- [ ] Exceptions include rationale, compensating controls, approvers, and expiry dates.
- [ ] Dossier includes version, reviewers, change references, and next review date.

## 25. Post-Lab Self-Assessment

Answer these questions using evidence from the exercise:

1. How many page notifications actually drove action? Did duplicate and non-actionable counts overlap?
2. Which SLO-impacting failure modes currently lack timely detection?
3. Which change reduced noise while preserving detection coverage? Which test proves it?
4. If a receiver fails for 15 minutes, does the team know queue oldest age and delivery status?
5. When a metric disappears, how does the system distinguish No Data from Normal?
6. Who owns each critical rule and who backs them up if the primary team does not respond?
7. Which exceptions remain open, when do they expire, and who accepted the risk?
8. Does the current dossier enable a new on-call responder to understand alerts and take first steps without asking the author?

Each answer should point to evidence or an action item. Where data is missing, document the gap explicitly rather than guessing.

## Conclusion

Reviewing an alerting strategy is an evidence-driven improvement cycle. Start with a baseline and scorecard; classify false positives, duplicates, missing detections, misroutes, and delivery failures; evaluate coverage against failure modes and SLOs; then pick small, tested changes with rollback plans. Re-measure noise alongside detection capability, response latency, and delivery reliability. A strategy dossier is complete only when it documents owners, objectives, rule inventories, routing, runbooks, security, test evidence, time-bounded exceptions, and the next review schedule.
