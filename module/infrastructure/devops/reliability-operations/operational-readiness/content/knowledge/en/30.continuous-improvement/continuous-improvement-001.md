# Selecting Metrics Reflecting Assessment Quality and Operational Outcomes

An Operational Readiness Review (ORR) only creates value when the organization can tell whether the assessment has been sufficiently reliable and how the service actually operates after go-live. A checklist with many boxes ticked does not prove the service is stable; conversely, a service that has not produced an incident in its first few days is not necessarily ready. It is necessary to select metrics that reflect both the **quality of the assessment process** and **operational outcomes after deployment**.

Good metrics help answer concrete questions: do critical requirements have evidence, are risks caught before release or do they escape to production, do alerts page the right person, are incidents detected and recovered within targets, do changes degrade the service, and do improvement actions reduce recurring issues. Each metric needs a definition, data source, owner, review cadence, and action when a threshold is breached.

Do not use a single composite score to declare readiness. A balanced set of metrics is needed that can be segmented by service tier, workflow, release, dependency, and time. Metrics support decisions; they do not replace qualitative evidence, mandatory criteria, or the risk-acceptance authority of an authorized decision-maker.

## 1. Two Groups of Outcomes to Measure

A readiness program should distinguish two groups:

| Group | Key question | Examples |
|---|---|---|
| Assessment quality | Is the assessment complete, focused, evidence-based, and able to catch issues before go-live? | Percentage of critical requirements with valid evidence; percentage of findings detected before production |
| Operational outcomes | Does the service meet user needs and is it operated, supported, and recovered effectively? | SLO attainment; incident severity; MTTR; change failure rate; restore test success |

The two groups are related but not identical. Good assessment quality increases the likelihood of detecting and addressing gaps before release; it does not guarantee there will be no new defects. Good operational outcomes for one week do not prove the assessment was complete if high load, batch cycles, or recovery scenarios have not yet occurred.

Track both over time to understand whether assessment quality correlates with operational outcomes.

## 2. Start from Goals and Decisions to Support

Do not pick a metric merely because a monitoring tool already provides it. First, identify the decision the metric needs to support:

- Is there sufficient evidence to pass the readiness gate?
- Are there any critical gaps that have not been resolved or accepted by the proper authority?
- Is it necessary to delay go-live, reduce scope, or add mitigation?
- Do alerts and on-call detect degradation before customers report it?
- Do changes increase incidents or consume error budget?
- Is system capacity sufficient for expected load and growth?
- Do backup, restore, and recovery meet approved objectives?
- Do post-ORR actions actually reduce recurrence?

Each metric needs to be tied to at least one goal, one consumer of the result, and one actionable response. If it is unclear who will act when a metric changes, that metric may only generate additional reporting.

## 3. Build a Metric Tree from Service Objectives

Metrics can be organized into layers:

1. **Business outcome:** users complete critical business workflows, and data and transactions are accurate.
2. **Service reliability:** availability, latency, correctness, and freshness meet SLI/SLO targets.
3. **Operational capability:** detection, response, recovery, capacity, and continuity work as intended.
4. **Assessment quality:** requirements are covered, evidence is trustworthy, findings are addressed, and risks are decided.
5. **Improvement effectiveness:** actions are completed and produce measurable changes in outcomes.

For example, the objective "customers can complete checkout" can link to business success rate, payment API availability, duplicate transaction rate, provider dependency health, alert detection time, and test coverage of failure paths. Do not measure service uptime alone if users still cannot complete transactions.

## 4. Distinguish Leading and Lagging Indicators

A **leading indicator** signals conditions or capabilities that can predict issues before consequences occur. A **lagging indicator** records results after an event has happened.

| Type | Examples | How to use |
|---|---|---|
| Leading | Percentage of alert routes tested; percentage of backup restore rehearsals passing; quota headroom; number of overdue actions | Detect weaknesses and intervene before an incident occurs |
| Lagging | Number of customer-impacting incidents; SLO misses; data loss; recovery duration; change failures | Evaluate actual outcomes and identify issues to improve |

Do not use leading indicators as a substitute for outcomes. Having complete runbooks does not prove on-call responders can execute them; a passing test page does not prove an alert will detect the right failure condition. Nor should you rely solely on lagging indicators, because waiting for an incident to expose a gap may be too late.

## 5. Metric Design Principles

A useful metric should satisfy:

- **Clear meaning:** everyone understands the same definition.
- **Relevant:** reflects a specific goal or decision.
- **Actionable:** when it changes, there is an owner and an appropriate response.
- **Reliable source:** data is collected consistently and is traceable.
- **Contextualized:** states the service, tier, workflow, release, and time window.
- **Comparable:** definitions and denominators remain stable across periods.
- **Right cadence:** updated fast enough for the decision being made.
- **Guardrailed:** avoids optimizing one metric at the expense of another quality attribute.

Not every metric needs to be real-time. Readiness evidence can be reviewed per release; SLIs need more frequent updates; improvement trends can be reviewed monthly or quarterly.

## 6. Write Metric Definitions Before Creating Dashboards

Each metric needs a data contract or dictionary entry:

| Field | Questions to document |
|---|---|
| Name/ID | What is the metric's name and stable identifier? |
| Purpose | Which decision or objective does it support? |
| Definition | What are the numerator, denominator, and calculation rules? |
| Unit | Percentage, seconds, requests, incidents, or days? |
| Scope | Which service, endpoint, tenant, region, or release? |
| Window | Per minute, hour, day, rolling 28 days, or per release? |
| Source | Which metric, event, test report, ticket, or audit record? |
| Owner | Who is accountable for the definition and data quality? |
| Target/threshold | What are the target, warning, and critical thresholds? |
| Exclusions | Which conditions are excluded from the calculation and why? |
| Segmentation | Does it need breakdown by tier, workflow, or dependency? |
| Action | Who does what when a threshold is breached? |

Definitions should be versioned. If the calculation changes, record the effective date and do not compare old and new time series directly if the two definitions are not equivalent.

## 7. Metrics for Requirement Coverage and Readiness Controls

Coverage metrics help identify which parts of a service have been assessed:

- Percentage of critical requirements with a corresponding test case or control.
- Percentage of requirements with reviewed and accepted evidence.
- Percentage of critical dependencies with an owner and health check.
- Percentage of important failure scenarios tested.
- Percentage of mandatory controls with evidence close to go-live.
- Number of mandatory gates not yet met.

Example:

\[
Evidence\ Coverage = \frac{\text{Number of applicable requirements with valid evidence}}{\text{Total number of applicable requirements}} \times 100\%
\]

The denominator must include only applicable requirements under the approved scope. Publish the count of Not Applicable items and who approved each exclusion.

A 98% coverage score is not automatically a Go if the missing 2% relates to restore, security, or a critical workflow. Reports must display mandatory gates and gap severity separately.

## 8. Measuring Evidence Quality

Not all evidence has equal value. The existence of a link does not mean the evidence is complete, for the right version, or reviewed.

You can track:

- Percentage of evidence with source, timestamp, and run/build ID.
- Percentage of evidence still valid at the time of ORR.
- Percentage of evidence accepted by reviewers.
- Percentage of conclusions traceable back to original tests, logs, traces, or records.
- Number of evidence items rejected for missing context or lack of representativeness.
- Number of controls backed only by self-attestation without verification.

Example:

\[
Evidence\ Validity\ Rate = \frac{\text{Evidence reviewed and accepted}}{\text{Evidence reviewed}} \times 100\%
\]

This metric does not replace content review. Reviewers need to define validity criteria, such as correct scope, correct version, sufficient context, not expired, and supporting the conclusion.

## 9. Measuring Traceability and Reproducibility

A trustworthy assessment must allow others to verify how a conclusion was reached from a requirement.

Reference metrics:

- Percentage of findings linked to a requirement/risk/test/evidence item.
- Percentage of test runs with build, config, and environment metadata.
- Percentage of critical tests with expected and observed results.
- Percentage of defects with reproduction steps and correlation ID.
- Percentage of critical results that can be re-run or re-verified.
- Number of conclusions changed after independent review due to insufficient evidence.

Do not assume every test must be fully reproducible; some external events or production data cannot be recreated identically. In those cases, store snapshots, queries, timestamps, and conditions sufficient to audit the conclusion.

## 10. Measuring Pre-Production Gap Detection

An important goal of ORR is to catch issues before production users are affected.

You can track:

- Number of findings detected during design/readiness/testing before go-live.
- Number of issues of the same type that only appear after go-live.
- Percentage of production incidents caused by a known control/gap.
- Percentage of critical defects closed and retested before release.
- Number of findings reopened after being marked complete.
- Number of expired risk acceptances not yet reviewed.

Do not judge a team as better merely because fewer findings were recorded. Few findings can reflect a healthy system, or a superficial assessment. Cross-check against coverage, evidence quality, and issues that escaped to production.

A useful metric is *readiness escape*: an issue that should have been detectable within the assessment scope but was only discovered after go-live. Define attribution criteria and review causes rather than automatically blaming reviewers.

## 11. Measuring Assessment Time and Efficiency

You can measure:

- Time from ORR request to decision.
- Wait time for evidence from owners.
- Blocker resolution time by severity.
- Percentage of reviews completed on schedule.
- Percentage of actions closed on time.
- Number of re-review cycles due to missing evidence or scope changes.

Separate active work time from dependency wait time. An ORR that takes longer because it uncovered a critical blocker may be a better outcome than a fast ORR that missed a problem.

Do not optimize review time by reducing reviewers, skipping verification steps, or lowering evidence standards. Speed only matters when decision quality is preserved.

## 12. Tracking Findings and Remediation

Finding metrics should show whether issues are resolved at the root:

- Findings by severity, category, and service.
- Percentage of findings with an owner and due date.
- Percentage of remediations completed on time.
- Median/percentile age of open findings.
- Percentage of findings reopened.
- Percentage of actions with acceptance evidence.
- Number of overdue risk acceptances.
- Percentage of corrective actions that reduce recurrence.

Example:

\[
On\text{-}time\ Closure = \frac{\text{Actions closed on or before due date}}{\text{Actions due in period}} \times 100\%
\]

Distinguish between an action marked Done and an action verified by a reviewer. A ticket closed because code was merged does not prove that alerts, runbooks, or recovery tests pass.

## 13. SLI/SLO and Business Experience Metrics

Operational outcomes should start from the experience users need:

- Availability of critical workflows.
- Latency by percentile, not just average.
- Request or transaction success rate.
- Correctness and data integrity.
- Data or event freshness.
- End-to-end business completion rate.

For example, for checkout:

\[
Checkout\ Success\ Rate = \frac{\text{Valid completed checkouts}}{\text{Valid started checkouts}} \times 100\%
\]

You must define "valid" and how to handle user cancellations, bots, retries, and dependency failures. If the denominator shifts, trends can be misinterpreted.

An SLI is how an aspect of service is measured; an SLO is the target for an SLI over a time window. Error budget represents the allowable margin of SLO non-attainment under policy. Analyze by critical workflow and customer segment rather than looking only at overall uptime.

## 14. Incident and Response Capability Metrics

Common metrics:

- Incident count by severity and customer impact.
- MTTD (Mean Time to Detect).
- MTTA (Mean Time to Acknowledge).
- MTTR, clearly defined as Mean Time to Restore/Recover or Resolve.
- Time from detection to containment.
- Percentage of incidents with an Incident Commander when required by policy.
- Percentage of incidents with a timeline, impact assessment, and post-incident review.
- Percentage of corrective actions completed.

Define start and end timestamps consistently. For example, MTTD can measure from the identified start of impact to system detection; if no reliable impact timestamp exists, document the estimation method.

Do not reduce MTTR merely by closing incidents early while customers are still impacted. Use customer impact, service recovery, and data integrity as guardrails.

## 15. Alert Quality and On-Call Metrics

Good alerts detect actionable conditions, reach the right person, and include enough context to act.

Track:

- Actionable alert rate.
- Percentage of pages acknowledged within target.
- Count of false positives and duplicate pages.
- Number of incidents detected by customers before monitoring.
- Percentage of alerts with a runbook and owner.
- Percentage of test pages succeeding.
- Percentage of alerts routed to the right rotation.
- Number of alerts with no clear action or no owner.

A reference definition:

\[
Actionable\ Alert\ Rate = \frac{\text{Alerts requiring action with recorded handling}}{\text{Total evaluated alerts}} \times 100\%
\]

The denominator and classification rules must be clear. Do not optimize actionable rate by deleting sensitive alerts or raising thresholds so high that incidents go undetected.

## 16. Change and Release Outcome Metrics

Track both deployment speed and stability:

- Deployment/change frequency.
- Change failure rate.
- Percentage of emergency rollbacks or roll-forwards.
- Change-related incidents within a defined window.
- Percentage of changes completing their observation window.
- Percentage of changes with a verified rollback plan.
- Percentage of changes rescheduled or exceeding their window.
- Time to recover after a change failure.

Example:

\[
Change\ Failure\ Rate = \frac{\text{Changes causing degradation, incident, or rollback per definition}}{\text{Total changes in scope}} \times 100\%
\]

Define what counts as a failed change, the attribution time window, and how emergency changes are handled. Do not compare teams with different scopes or change types without segmentation.

High deployment frequency alone is not good; a low change failure rate can also happen simply because a team rarely deploys. Use these metrics together with SLOs, customer impact, and lead time.

## 17. Capacity, Performance, and Dependency Metrics

Evaluating operational capacity requires looking at:

- Peak/average throughput and concurrency.
- p95/p99 latency of critical workflows.
- CPU, memory, storage, connection pool, and queue saturation.
- Capacity headroom by service tier.
- Forecast of when thresholds will be hit.
- Remaining provider quota and throttling rate.
- Dependency availability, latency, and error rate.
- Queue age, backlog, and drain time.

A system with low utilization today can still lack capacity when batch jobs run or traffic spikes. Measure seasonal peaks and appropriate stress scenarios.

Do not aggregate dependencies into a single availability number if one critical dependency can break the entire workflow. Analyze dependencies by business path and failure mode.

## 18. Backup, Restore, and Continuity Metrics

A successful backup job only proves data was written according to the backup mechanism; it does not prove the service can be recovered.

Track:

- Backup job success rate and backup freshness.
- Restore rehearsal success rate.
- Actual restore time versus RTO.
- Actual data loss window versus RPO.
- Percentage of recovery tests covering required dependencies.
- Percentage of continuity actions overdue.
- Percentage of critical scenarios rehearsed within the cycle.

Measure RTO from recovery trigger under the approved definition until the business service operates within criteria, not just until the database comes online. RPO should be based on the recovery point and the latest recoverable data timestamp.

## 19. Toil and Operational Capability Metrics

Toil is manual, repetitive work that can be reduced through automation or process improvement. You can measure:

- On-call hours spent on repetitive operations.
- Number of manual steps per incident/change.
- Percentage of runbook steps automated.
- Number of times specialists must be paged for the same task.
- Number of errors caused by manual operations.
- Percentage of operational tasks completed without escalation.

Not every manual operation is bad. Some decisions require human control because of high risk. The goal is to reduce avoidable toil and increase consistency, not to automate destructive actions without guardrails.

## 20. Measure Improvement Results, Not Just Action Counts

A program can close many action items while problems keep recurring. Measure post-remediation effectiveness:

- Incident frequency for the same cause before and after.
- False alert rate after alert tuning.
- Recovery time after runbook improvements.
- Backup restore pass rate after automation.
- Quota throttling occurrences after adding a rate limiter.
- Access request turnaround after workflow improvements.
- Recurring defect count after release process changes.

Comparisons should use the same definitions, scope, and time window, or explicitly note differences. When multiple changes happen together, do not claim a single action was the sole cause of improvement.

## 21. Avoid Vanity Metrics and Metric Gaming

A metric can incentivize undesirable behavior if used as a reward/punishment KPI without guardrails:

- Lowering incident count by downgrading severity or not opening incidents.
- Lowering MTTR by closing tickets before service recovery.
- Increasing pass rate by skipping hard tests.
- Increasing coverage by marking items Not Applicable without review.
- Increasing action closure by closing tickets without evidence.
- Reducing alert noise by disabling important alerts.
- Lowering change failure rate by not linking incidents to changes.

To mitigate this:

- Combine quantitative metrics with evidence sampling reviews.
- Track both outcomes and data quality.
- Maintain an audit trail and versioned definitions.
- Do not use a single metric to rank teams.
- Review unusual shifts in denominators or severities.
- Establish challenge mechanisms and independent review.

## 22. Segment Data to Avoid Misleading Comparisons

Aggregated metrics can hide severely impacted customer groups or workflows.

When appropriate, segment by:

- Service tier and criticality.
- Business workflow/API endpoint.
- Region, availability zone, and tenant.
- Customer segment or transaction type.
- Release/build/config version.
- Dependency/provider.
- Peak hours, batch windows, and seasonality.
- Incident severity and category.

Mind cardinality and privacy. Do not put customer identifiers or secrets into metric labels if that creates risk or unbounded series explosion.

When comparing two groups, check traffic mix, load, complexity, and scope. A team operating a service with many dependencies cannot be fairly compared against a small service using raw incident counts alone.

## 23. Choose Baselines, Targets, and Thresholds

Three concepts to distinguish:

- **Baseline:** the measured state over a reference period.
- **Target:** the desired or committed level to achieve.
- **Threshold:** the boundary that triggers an alert or action.

A baseline must represent operational cycles, load, and seasonality. Targets should derive from business needs, SLOs, service tiers, and realistic capability. Thresholds must fire early enough that the team still has time to act.

Do not set a target simply because current performance makes it easy to hit. If the baseline is already poor, identify the gap and an improvement plan rather than lowering the target to produce a green report.

## 24. Define Measurement Cadence and Observation Windows

Metrics change at different rates:

| Cadence | Examples | Purpose |
|---|---|---|
| Real-time/minute | Error rate, latency, queue lag, page status | Incident detection and response |
| Daily | Incidents, change outcomes, quota consumption | Operational monitoring and short-term trends |
| Per release | Evidence coverage, gate status, escaped findings | Assessing readiness of a specific release |
| Weekly | Open action age, on-call load, alert quality | Coordinating improvements |
| Monthly/quarterly | SLO trend, recurring incidents, capacity forecast, continuity exercises | Evaluating long-term trends and investments |

Do not draw conclusions about SLO effectiveness from too short a window. Nor should you wait until quarter-end to fix a critical alert that is failing today.

## 25. Verify Metric Data Quality and Completeness

Before using metrics for ORR or management review, verify:

- Events are emitted at the right point and from the right component.
- Timestamps are synchronized and timezones are explicit.
- Denominators are not missing traffic or double-counting.
- Retries and duplicate events are handled properly.
- The telemetry pipeline does not drop significant data.
- Metrics have consistent labels and scope.
- Dashboards query the right service/environment.
- Retention is long enough for the comparison window.
- Instrumentation changes are recorded.
- Access permissions and data handling follow policy.

If data is incomplete, document confidence levels and do not present numbers as absolute truth. A dashboard with polished charts does not guarantee accurate input data.

## 26. Build a Balanced Scorecard

A scorecard can group metrics into four perspectives:

| Perspective | Key metrics | Question |
|---|---|---|
| Assessment quality | Evidence coverage/validity, critical gaps, traceability, escaped findings | Is the assessment catching the right issues? |
| Reliability/customer | SLO attainment, workflow success, customer-impacting incidents | Is the service meeting user needs? |
| Response/recovery | MTTD, MTTA, restore time, RTO/RPO tests | Can the team detect and recover effectively? |
| Improvement/change | Change failures, action closure with evidence, recurrence, toil | Are improvements reducing recurring problems? |

Do not roll everything into a single total score without an approved, validated weighting model. Display critical gates separately so a good metric does not mask a mandatory failure.

## 27. Example Scorecard for a New Service

| Metric | Baseline | Target/guardrail | Current period | Action |
|---|---:|---:|---:|---|
| Evidence validity | Not yet established | 100% critical evidence reviewed | 96%; missing restore evidence | Hold readiness gate |
| Critical dependency owner coverage | 80% | 100% | 100% | Maintain contact reviews |
| Checkout success SLI | 99.3% | SLO 99.9% | 99.92% | Monitor by provider |
| Page acknowledgement | 92% within target | >= 98% | 99% | Continue rotation tests |
| Restore rehearsal | Not measured | Meets RTO/RPO | RTO exceeded by 18 minutes | Optimize recovery workflow |
| Change failure rate | 8% | Per service tier target | 5% | Continue canary |
| Overdue critical actions | 2 | 0 | 0 | Track new actions |

Numbers are illustrative examples, not standard thresholds. A service is evaluated only against targets approved by the organization. In this example, meeting SLO and page acknowledgement cannot compensate for incomplete restore evidence or failing RTO.

## 28. Example Metric Dictionary

~~~yaml
metrics:
  - id: readiness.evidence_validity
    name: Evidence validity rate
    purpose: "Assess ORR evidence quality"
    numerator: "Evidence items reviewed and accepted"
    denominator: "Evidence items reviewed"
    unit: percent
    scope: "service and release"
    window: "per ORR"
    source: "ORR evidence register"
    owner: "readiness-review-lead"
    target: 100
    action: "Review rejected or missing evidence before gate decision"

  - id: service.checkout_success
    name: Checkout success rate
    purpose: "Measure completion of checkout business workflow"
    numerator: "Valid checkout transactions completed"
    denominator: "Valid checkout attempts"
    unit: percent
    scope: "production workflow"
    window: "rolling 28 days"
    source: "business transaction telemetry"
    owner: "checkout-service-owner"
    target: 99.9
    action: "Investigate SLO burn and customer-impacting failure"
~~~

This is a structural example. Before using it, explicitly define how valid transactions are filtered, how retries are handled, test traffic exclusions, and data source verification. Targets must come from approved SLOs/policies, not copied mechanically from examples.

## 29. Run Periodic Metric Reviews

A metric review session should follow a structured sequence:

1. Confirm data quality and definition changes.
2. Review critical gates and metrics breaching thresholds.
3. Analyze trends by service, workflow, and release.
4. Correlate outcomes with incidents, changes, and dependencies.
5. Check whether prior findings/actions actually reduced recurrence.
6. Identify new gaps and root-cause hypotheses.
7. Select actions with owners, due dates, and expected outcomes.
8. Record decisions, risk acceptances, and next review date.

Include Service Owners, SRE/Operations, Engineering, Product/Business, and relevant dependency owners. Do not turn the meeting into reading dashboards aloud; decide what to change based on the data.

## 30. Establish a Continuous Improvement Loop

A loop can follow this cycle:

~~~mermaid
flowchart TD
    A[Define goals and metrics] --> B[Collect evidence and telemetry]
    B --> C[Check data quality]
    C --> D[Analyze trends, gaps, and outcomes]
    D --> E[Prioritize risks and actions]
    E --> F[Execute remediation]
    F --> G[Retest and re-measure]
    G --> H{Results met?}
    H -->|Yes| I[Standardize and update baseline]
    H -->|No| D
    I --> A
~~~

Each action should carry a hypothesis: "If we do X, metric Y will move in direction Z within timeframe T." Then re-measure to verify whether the improvement worked. If not met, revisit the hypothesis, data, and causes.

## 31. Manage Metric Ownership and Governance

For each metric, define:

- Metric owner accountable for definition and interpretation.
- Data owner accountable for source and data quality.
- Dashboard/platform owner accountable for pipeline and display.
- Service Owner using results for decisions.
- Reviewers/auditors authorized to inspect sources and calculation logic.

Metric changes need review when instrumentation, SLOs, service boundaries, traffic classification, or incident counting rules change. Store versions, effective dates, and migration notes.

Do not let each team define MTTR, change failure, or actionable alerts differently and then compare them directly.

## 32. Common Mistakes When Selecting Metrics

- **Counting uptime only:** ignoring correctness and workflow completion.
- **Measuring pass rate only:** hiding coverage gaps and serious defects.
- **Using low finding counts as an achievement:** can encourage superficial reviews.
- **Omitting denominator definitions:** ratios cannot be compared.
- **Omitting time windows:** trends and targets are misread.
- **Using averages instead of percentiles:** hiding tail latency.
- **Aggregating dependencies:** hiding a critical single point of failure.
- **Not separating leading and lagging indicators:** detecting issues only after incidents.
- **Using vanity metrics as KPIs:** driving data manipulation.
- **Not checking telemetry quality:** making decisions from flawed dashboards.
- **Closing actions without evidence:** completed action counts rise while outcomes stay flat.
- **Failing to segment:** impacted customer groups or workflows are masked.
- **Failing to update definitions:** comparing periods using different calculation logic.

## 33. Incorporating Metrics into Operational Readiness Reviews

ORR needs to confirm that the metric suite adequately reflects assessment quality and post-go-live operational capability.

| Review domain | Questions to answer | Appropriate evidence |
|---|---|---|
| Metric purpose | Which goal/decision does the metric support? | Metric dictionary and service objectives |
| Assessment quality | How are coverage, evidence validity, and traceability measured? | ORR evidence register and test matrix |
| Finding effectiveness | Do findings/actions have owners, deadlines, and outcomes? | Risk/action tracker and closure evidence |
| Business/service SLI | Do critical workflows have appropriate SLIs/SLOs? | SLI definitions, dashboards, and SLO reports |
| Incident response | How are detection, acknowledgement, and restore measured? | Incident timelines and paging reports |
| Alert quality | Are alerts actionable with owners and valid routes? | Alert inventory and page tests |
| Change outcome | Are change failures and rollbacks recorded consistently? | Change records and incident linkage |
| Capacity/dependency | Are headroom, quotas, and dependency risks tracked? | Capacity dashboards and provider usage |
| Continuity | Do backup/restore and recovery have measurable results? | Restore reports and RTO/RPO evidence |
| Improvement | Do actions reduce recurrence or toil? | Before/after trends and review records |
| Data quality | Are sources, denominators, windows, and retention trustworthy? | Metric definitions, pipeline health, and audits |
| Governance | Are metric owners, targets, and thresholds approved? | Ownership matrix and decision log |

Before the review, the Service Owner should prepare the metric dictionary, baselines, targets, dashboards, SLO reports, assessment scorecard, incident/change trends, action effectiveness, and data exceptions. Reviewers should inspect failing metrics as well as metrics showing anomalous denominators or source quality issues.

If a critical metric lacks a reliable source, document the limitation and alternative measurement. Never conclude a control is effective simply because no alert or incident has been recorded.

## 34. Metric Selection and Operations Checklist

1. Every metric is tied to a specific goal or decision.
2. Assessment quality and operational outcomes are tracked separately.
3. Leading and lagging indicators are balanced.
4. Metrics have definitions, units, numerators, denominators, and time windows.
5. Scope, segmentation, exclusions, and sources are documented.
6. Metric owners and data owners are assigned.
7. Baselines, targets, and thresholds are justified and approved.
8. Readiness coverage does not obscure critical gates.
9. Evidence validity and traceability are checked.
10. Findings/actions are tracked until closure evidence is verified.
11. SLIs reflect critical workflows and business outcomes.
12. Incident, alert, change, and recovery metrics use consistent timestamps/semantics.
13. Capacity and dependency metrics reflect peaks, quotas, and headroom.
14. Restore/recovery metrics measure business outcomes, not just technical steps.
15. Improvements are evaluated via before/after outcomes and recurrence.
16. Metrics have guardrails to discourage gaming.
17. Data is appropriately segmented and protects privacy.
18. Data quality, retention, and instrumentation changes are verified.
19. Metrics are reviewed on a cadence suited to the rate of change.
20. Actions from reviews have owners, deadlines, and expected outcomes.
21. Metric dictionaries and targets are versioned.
22. ORR stores dashboards, reports, and traceable decisions.

Choosing the right metrics gives the organization visibility into both the quality of readiness decisions and post-go-live operational results. When metrics are clearly defined, backed by trustworthy data, owned accountably, and paired with guardrails, teams can catch gaps early, evaluate genuine improvements, and refine operations based on evidence.
