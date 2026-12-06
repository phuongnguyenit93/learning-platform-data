# Evaluating Missed Detections Using Confirmed Incidents

An alerting system can appear stable for weeks while still missing the exact kinds of outages it is supposed to catch. Dashboards may show an SLO breach, customers may report errors, or an incident may be confirmed, all without a corresponding page. Looking only at fired alerts hides the incidents the alerting system failed to surface.

Evaluating missed detections (missed incident review or false negative analysis) starts from independently confirmed incidents, reconstructs the timeline, and inspects the entire alerting pipeline. The goal is to determine why a signal failed to appear on time, failed to reach the right person, or failed to trigger the required response—and from there improve metrics, rules, thresholds, routing, grouping, inhibition, runbooks, and tests.

This lesson belongs within **DEVOPS_ALERTING_STRATEGY**: designing actionable operational alerts grounded in service health, SLOs, and user impact. Reviews must examine both detection quality and the ability to deliver alerts to the on-call team.

After this lesson, learners can:

- Determine whether a confirmed incident falls within a rule's detection scope.
- Distinguish rule false negatives from metric collection, evaluation, routing, suppression, and notification delivery failures.
- Reconstruct a timeline from user impact to when the alert should have fired and when the on-call team was notified.
- Identify conditions causing rules to miss, such as thresholds, windows, labels, low traffic, missing data, or wrong SLIs.
- Assess coverage across confirmed incidents without extrapolating from tiny samples.
- Convert findings into owned changes with regression tests and validation criteria.

## 1. What Is a False Negative in Operational Alerting?

In alerting, a false negative occurs when a condition within a defined detection scope happens, yet the system fails to produce the required alert within the required timeframe. For example, the checkout SLO is breached long enough to meet page criteria, yet the rule does not fire.

Not every incident is automatically a false negative. An incident may lie outside a rule's scope, fall below published thresholds, or represent a risk monitored through another process. Reviews must compare the event against previously defined objectives, scope, and detection criteria.

### Four Outcomes to Distinguish

| Outcome | What Happened | Classification |
|---|---|---|
| No input signal | Metric was not scraped, instrumentation failed to record, or SLI does not represent impact | Coverage/telemetry gap |
| Signal exists but rule did not fire | Expression, threshold, window, labels, or data state did not match | Detection false negative |
| Rule fired but alert missed the right person | Route, grouping, inhibition, silence, receiver, or delivery failed | Notification/routing miss |
| Responder received alert but could not act in time | Message lacked context, owner was unclear, runbook unusable, or escalation failed | Response/actionability gap |

Accurate classification directs fixes to the right layer. If a rule fired but the notification was misrouted, changing thresholds will not fix the cause. If the metric was never collected, tweaking PromQL cannot recover the signal.

### Distinguishing False Negatives from Useful Early Warnings

A rule might not page during an event because the condition stayed below page threshold, while still emitting a helpful warning or ticket. That is not necessarily a false negative if the rule's goal is to page only at a defined impact level. Conversely, if the SLO page condition was met yet only a warning or nothing was sent, treat it as a miss against the response policy.

State each rule's objective clearly:

- Detect ongoing user impact.
- Detect risk before SLO/SLA breach.
- Detect saturation likely to cause outages if left unaddressed.
- Detect telemetry loss or failures within the alerting system itself.

Do not judge all rule types by a single generic criterion.

## 2. Starting from Confirmed Incidents

Incident sources must rely on evidence independent of the alerts under evaluation. Selecting incidents solely from fired alerts guarantees that unalerted outages never enter the review sample.

Valid sources include:

- Incidents confirmed by an incident commander or operational process.
- User, customer, or support reports with specific timestamps and scope.
- SLI/SLO dashboards showing verifiable breaches.
- Synthetic transactions or business events recording failed journeys.
- Logs, traces, or transaction records confirming errors.
- Investigated reports of data loss, missed job SLAs, or corrupted transactions.

### Verifying Evidence Quality

Before accepting an event as an eligible incident for review, document:

1. What happened to users or workloads?
2. What evidence confirms the incident and its start time?
3. Which services, regions, tenants, endpoints, or job types were impacted?
4. Which SLI/SLO or SLA was affected?
5. How long did the outage last, and how was it discovered?
6. Did any workaround or auto-recovery alter the signal?

Do not use ticket creation time as impact start time if customers experienced errors earlier. Likewise, do not use incident closure time as recovery time if SLIs or backlogs had not yet returned to normal.

### Identifying Which Rule Should Have Detected It

Inspect the objective and scope of rules that existed at the time of the incident. Check:

- Which service, region, and workload was the rule built for?
- Which metrics and labels did it use?
- What were the threshold, window, and pending duration?
- Was the rule enabled in that environment?
- What were the expected severity and response channel?
- Was there an approved exception or maintenance window?

Never evaluate a rule against a modified definition written after the incident occurred. Preserve the configuration active at the time to avoid shifting criteria with hindsight.

## 3. Reconstructing the Full Alerting Path Timeline

A timeline is the primary tool for separating detection misses from notification misses. Gather timestamps from metric sources, Prometheus, Alertmanager, notification receivers, and incident management tools.

### Essential Milestones

| Milestone | Meaning |
|---|---|
| T0 – Impact starts | User or workload impact begins per independent evidence |
| T1 – Metric changes | Source metric begins reflecting the anomaly |
| T2 – Scrape/ingest | Samples reach Prometheus or the observability backend |
| T3 – Rule evaluation | Prometheus evaluates the rule expression |
| T4 – Pending begins | Alert instance enters pending if a `for` duration is configured |
| T5 – Firing | Condition persists long enough and alert transitions to firing |
| T6 – Alertmanager receives | Alertmanager receives the alert |
| T7 – Notification sent | Receiver dispatches the notification |
| T8 – Notification delivered | Destination channel confirms delivery if receipts exist |
| T9 – Human acknowledged | On-call responder accepts responsibility |
| T10 – Mitigation starts | First impact-reducing action begins |
| T11 – Service recovers | SLI/SLO and workload confirm recovery |

Not every system records all timestamps. Mark which timestamps come from logs, metrics, events, or estimates; never present unverified estimates as exact facts.

### Example Timeline

| Time | Event |
|---|---|
| 14:02 | Checkout begins seeing rising failed transactions |
| 14:03 | Error ratio on dashboard crosses SLO threshold |
| 14:03 | Rule enters pending as condition begins matching |
| 14:08 | Rule should transition to firing after 5 minutes, but no firing alert appears |
| 14:10 | Customer support opens incident after multiple reports |
| 14:14 | On-call confirms outage via synthetic transaction |
| 14:20 | Traffic reduced toward failing dependency |
| 14:31 | Transaction success rate recovers |

In this example, inspect rule evaluation and input data between 14:03 and 14:08. If Prometheus lacked series due to a scrape gap, it is a telemetry gap. If series were present yet the expression returned no result, it is a detection miss. If the alert fired yet no notification went out, the review moves to Alertmanager and delivery.

### Computing Detection Latency

Detection latency = alert firing time minus impact start time.

Notification latency = notification delivered time minus alert firing time.

Acknowledgement latency = responder ack time minus notification delivered time.

These calculations are meaningful only when timestamps share a time zone and sufficient precision. If clocks drift across services, Prometheus, and notification providers, note the skew and use synchronized timestamps or time intervals rather than false precision.

## 4. Inspecting Layer by Layer: Signal, Rule, Routing, and Response

### Layer 1: Instrumentation and Source Metrics

Ask:

- Does the service export the required metrics?
- Do metrics have the right units, type (counter/gauge/histogram), and labels?
- Was instrumentation bypassed on a code path or endpoint?
- Were samples dropped, delayed, reset, or scraped from the wrong target?
- Does the metric accurately represent the user journey and failure mode?

An API may return HTTP 200 while a business operation fails inside the payload. If the SLI counts only HTTP statuses, the rule will miss that class of business errors. Similarly, a batch job can process messages while writing corrupt data; high throughput does not prove correct output.

### Layer 2: PromQL and Rule Evaluation

Ask:

- Did the expression return series during the incident?
- Did aggregation drop an important region, tenant, or status?
- Do `rate`/`increase` use suitable windows and handle counter resets?
- Was the threshold too high or the pending duration too long?
- Did a traffic floor filter out low-volume yet critical flows?
- Did a label mismatch cause vector matching to yield empty results?
- Were dependent recording rules evaluated and stored on time?

### Layer 3: Alertmanager

If the alert instance fired:

- Did Prometheus send the alert to Alertmanager?
- Was the alert grouped into another notification that obscured it?
- Did an inhibition rule suppress the alert beyond its intended scope?
- Did a silence match too broadly or remain active?
- Did route matchers match the actual labels?
- Did the receiver point to the right team and channel?

### Layer 4: Notification Delivery

- Did the receiver accept the request?
- Did the webhook, email, chat, or paging provider return errors?
- Were there rate limits, quotas, expired credentials, or a provider outage?
- Were retries executed and bounded?
- Did delivery receipts confirm the notification reached its destination?

### Layer 5: Human Response

- Did the notification include impact, owner, and runbook?
- Was someone on-call and authorized to act?
- Did escalation trigger if the page was unacknowledged?
- Did the runbook provide safe verification and mitigation steps?
- Was incident command clear when multiple teams participated?

A single incident can involve gaps across multiple layers. Document each gap separately and identify which slowed detection and which slowed response.

## 5. Common Reasons Rules Miss Incidents

### Thresholds Do Not Reflect SLO or User Impact

Thresholds chosen from infrastructure baselines rather than user outcomes—such as CPU staying normal while a dependency times out, or error ratio crossing threshold only after most users fail. Re-evaluate metrics and thresholds against SLIs/SLOs, not just resource usage.

### Overly Long Windows and Pending Durations

A rule may combine a long rate window with a long `for` duration, pushing detection latency past the allowed response budget. Sum total delay across scrape interval, evaluation interval, query window, pending duration, and notification delivery.

### Traffic Floors Filtering Out Critical Cases

A minimum request-rate condition stabilizes ratios at low sample counts. However, low-traffic endpoints like password resets, admin operations, or high-value transactions may still require paging on small numbers of failures. Consider synthetic checks or event-based SLIs instead of a blanket traffic floor.

### Aggregation Hiding Segments

Global error ratios can look low even when one major region or tenant fails completely. Inspect aggregations and split by meaningful failure domains. Avoid raw averages when percentiles, maxima, or segmented rates expose impact.

### Label Mismatches and Vector Matching

PromQL may fail to match two vectors if one side retains an extra label. A recording rule might generate series while the alert expression returns empty. Inspect real label sets and matching modifiers carefully.

### No Data Mistaken for Healthy

If a metric disappears, alerts built on it may produce no series to evaluate. No data is not zero errors. Build dedicated alerts for scrape failures, down exporters, and missing telemetry.

### Unloaded Rules or Evaluation Errors

Rule files may fail to load after deployment, a rule group may error out during evaluation, or queries may time out. Inspect the rules page, Prometheus logs, evaluation failure metrics, and group execution times.

### Overly Broad Suppression

Silences, inhibitions, or grouping can hide needed notifications or bury them inside noisy summaries. Review matchers, `equal` labels, silence expirations, and active inhibitions at the time of the outage.

### Wrong Ownership or Receiver

The alert fired, but routed to a team that does not own the service, a retired receiver, or an escalation policy lacking backups. This is a notification/actionability gap rather than an expression false negative.

## 6. Cross-Checking Incidents with Metrics and PromQL

### Verifying Input Data Across the Time Window

Query the source metrics in Prometheus for the incident timeframe. Check:

- Were samples present continuously?
- Were there counter resets or scrape gaps?
- Did labels change after a rollout?
- Do the metrics capture the failing requests or jobs?
- Were there differences across regions, tenants, or versions?

If historical data expired past retention or lives elsewhere, state those limitations explicitly. Never infer that a metric did not exist simply because old data can no longer be queried.

### Comparing the Current Expression Against Diagnostic Variants

Suppose the current rule uses:

~~~promql
service:http_error_ratio:rate5m{service="checkout"} > 0.05
~~~

To check impact by region, query the source metric with regional breakdown:

~~~promql
sum by (service, region) (
  rate(http_requests_total{service="checkout",status=~"5.."}[5m])
)
/
sum by (service, region) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

The second query is an investigative expression, not automatically a drop-in replacement rule. It may reveal a single region breaching threshold while the service-wide ratio remains low. Before using it to change rules, verify labels, denominators, traffic, and SLI definitions.

### Checking Low Samples and Low-Volume Events

Ratios fluctuate sharply at low request volumes. Using a traffic floor alone may keep a rarely called endpoint from ever firing. Consider:

- Steady synthetic transactions representing the user journey.
- Event-based SLIs for critical operations.
- Separate alerts on absolute error counts when every failure has major impact.
- Tenant- or region-specific conditions with tailored baselines.

Never lower traffic floors or thresholds mechanically. Base changes on potential harm and test under both low and high traffic.

## 7. Evaluating Coverage Across Confirmed Incidents

A single incident can expose one gap, but it cannot characterize overall system coverage. Build a representative incident dataset across services and failure modes.

### Creating the Review Dataset

Each record should include:

- Incident ID or internal reference.
- Service, environment, region, and workload.
- Failure mode and user impact.
- Related SLI/SLO or SLA.
- Impact start and end timestamps.
- Rule(s) expected to detect it.
- Whether the alert fired, when it fired, and where it routed.
- Outcome classification and confidence level.
- Improvement action and verification status.

Avoid putting personal data or sensitive fields into labels or reports unnecessarily. Use controlled references and aggregated data in line with access policies.

### Confusion Matrix for Alerting

When working with a well-defined labeled event set, you can use a matrix:

| | Confirmed Incident/Risk | No Corresponding Incident/Risk |
|---|---|---|
| Alert detected | True positive | False positive or early warning needing review |
| No alert | False negative if within rule scope | True negative in observed set |

In real operations, the true negative cell is hard to quantify because not every moment is fully labeled. Avoid computing overall accuracy from raw alert counts alone. Focus on confirmed incidents, positive tests, and evidence-backed reviews.

### Useful Ratios

Detection coverage across eligible incidents:

Coverage = eligible incidents detected / total reviewed eligible incidents.

Miss rate:

Miss rate = eligible incidents missed / total reviewed eligible incidents.

Detection delay:

Detection delay = alert firing time minus impact start time.

A positive detection delay means the alert fired after impact began. A negative value means the alert fired before confirmed user impact. Keep definitions consistent in reports, and never label an early alert a false positive merely because it preceded user-visible impact.

Include in the denominator only incidents the rule was responsible for detecting. Track out-of-scope incidents, missing-data cases, and insufficient-evidence cases separately. Never drop a hard-to-explain incident just to boost coverage numbers.

### Grouping to Find Systemic Gaps

Analyze misses by:

- Service and owner team.
- Failure mode: latency, error, saturation, data integrity, dependency, availability.
- Region, tenant, environment, or version.
- Metric type: counter, gauge, histogram, business event.
- Gap cause: instrumentation, PromQL, threshold, no data, routing, suppression, delivery.
- Expected severity and response channel.

Grouping reveals when multiple missed incidents share a single design flaw rather than patching alerts one by one.

## 8. Example: Checkout Incident Missed Due to Global Aggregation

A confirmed incident showed checkout in `region-a` failing nearly 100% for 12 minutes. `region-b` and `region-c` operated normally. The current rule computes error ratio across the entire service and pages when the ratio exceeds 5% for 5 minutes.

Because `region-b` and `region-c` carry much heavier traffic, the global error ratio reached only 2.1%, never crossing threshold. Regional dashboards showed `region-a` at a 68% error rate, synthetic transactions failed, and customers could not complete checkout.

**Review finding:** source metrics had full data; Prometheus scraped normally; the recording rule aggregated away the `region` label; the alert expression produced no firing instance. This is a detection false negative caused by aggregation scope.

**Improvement:** create recording rules by `service` and `region`; retain the service-wide aggregate SLI; add regional alerts where traffic is representative plus synthetic checks for critical journeys. Add a test where one region fails while others stay healthy.

**Verification:** data replay or unit tests show the new rule fires for `region-a`, avoids false pages from a few errors in low-traffic regions, and keeps overall alerting intact. Monitor in canary after deployment before widening rollout.

## 9. Example: Signal Exists Yet Notification Never Reaches On-Call

A database outage exhausted the API's connection pool. The Prometheus alert transitioned to firing and the Alerts UI showed accurate labels. Yet no page was sent.

Timeline reconstruction showed Alertmanager received the alert, but an inhibition rule suppressed alerts labeled `category="database-dependent"` whenever `DatabaseUnavailable` fired. Both source and target alerts lacked the `cluster` label due to inconsistent instrumentation. When `cluster` was listed under `equal`, missing labels on both sides were treated as matching empty values; inhibition thus applied wider than the intended failure domain and hid a user-impact alert.

**Review finding:** Prometheus detected accurately; the gap lay in inhibition/routing. This is not a PromQL false negative, yet it is a missed notification and still a critical gap in the alerting system.

**Improvement:** standardize the `cluster` label at the source; constrain inhibition to low-level symptom alerts in the same database/cluster; keep user-impact alerts unsuppressed; add tests for missing labels, differing clusters, and source resolution. Test routes with a test receiver to confirm alerts reach the right team.

## 10. Blameless Root Cause Analysis

A missed incident typically stems from multiple conditions:

- SLIs do not reflect the real user journey.
- Metrics lack breakdown by region or tenant.
- Thresholds were derived from unrepresentative baselines.
- Rules use long `for` durations to cut noise without balancing against response targets.
- Telemetry gaps lack dedicated alerts.
- Routing and ownership drifted out of sync.
- Runbooks lack verification steps or escalation paths.

Reviews should examine system conditions and design choices made at the time. Ask:

- What information did the team have when designing the rule?
- Which assumptions ceased to hold?
- What mechanism existed to detect when assumptions broke?
- Which test could have caught the gap before rollout?
- What is the smallest change that reduces recurrence probability?

Avoid blame-oriented questions like "Who forgot to create the alert?". Ask instead: "What conditions kept this failure mode from generating a collected or properly routed signal?"

## 11. Turning Review Findings into Improvements

Every finding needs an owner, priority, due date, and verification criteria.

| Finding | Possible Action | Completion Evidence |
|---|---|---|
| SLI misses business failures | Add business events or synthetic checks | Test of failed transaction produces expected signal |
| Aggregation hides one region | Regional recording rules and alerts | Test with one failing region and healthy peers |
| Threshold/`for` detects too late | Tune window/threshold to SLO | Incident replay achieves target detection delay |
| Telemetry gap unalerted | Add scrape/exporter missing alert | Test dropping target triggers dedicated alert |
| Inhibition masks user impact | Narrow matchers and `equal` labels | Test source/target, distinct clusters, and source resolve |
| Misrouted to wrong team | Fix ownership labels and notification policy | Test receiver receives expected alert |
| Unactionable runbook | Add verification, mitigation, stop conditions, and escalation | Drill completed against acceptance criteria |

### Prioritizing Actions

Prioritize by:

1. Potential harm if the miss repeats.
2. Likelihood and blast radius of the failure mode.
3. Time required to fix and deploy.
4. Verifiability via tests or replay.
5. Risk of introducing false positives or page noise.

A change that boosts coverage yet floods responders with false pages also needs tuning. The goal is reliable, actionable detection—not simply increasing alert volume.

## 12. Regression Testing Using Confirmed Incidents

Past incidents are valuable test material. Turn timelines, metrics, and failure modes into repeatable tests.

### Testing Approaches

- Prometheus rule unit tests: feed time-series inputs and verify recording/alert rule outputs.
- Historical replay: replay stored metric data in a test environment where data and tooling allow.
- Synthetic tests: run controlled transactions or requests to validate business SLIs.
- Fault injection: inject dependency failures, latency, timeouts, or scrape drops in staging.
- Alertmanager route tests: send synthetic alerts to check grouping, inhibition, and receivers.
- Notification delivery tests: verify receivers and escalation reach test endpoints.

### Regression Test Matrix

| Scenario | Expected Outcome |
|---|---|
| One region fails, peers stay healthy | Regional alert fires; aggregate does not hide miss |
| Low traffic yet critical transaction fails | Synthetic or event-based signal detects |
| Counter reset during incident | `rate` avoids wrong values or missed detections |
| Scrape target disappears | Missing-telemetry alert fires |
| Recording rule lacks input series | Clear no-data state or telemetry alert triggers |
| Inhibition source fires in same cluster | Only appropriate secondary alerts are suppressed |
| Inhibition source in different cluster | Alerts for independent failure domains still deliver |
| Route missing team label | Controlled, observable fallback catches alert |
| Notification provider fails | Delivery failure logged and escalation/fallback activates |
| Alert firing without ack | Escalates to backup person or team |

### Tests Must Check More Than `alertname`

A solid test verifies:

- The alert fires within the target timeframe.
- Labels contain accurate `service`, `region`, `severity`, and `team`.
- Annotations include proper summary, impact, and runbook.
- Alertmanager grouping and inhibition match the intended scope.
- The test receiver receives the notification.
- Resolved events dispatch upon recovery.
- No critical alert is masked in edge cases.

Never send test pages to production on-call schedules. Use staging or test receivers verified not to page live responders.

## 13. Measuring Post-Improvement Effectiveness

After fixing rules, keep monitoring during observe/canary phases and post-promotion.

Key metrics:

- Coverage across eligible incidents.
- Miss rate by failure mode.
- Detection delay or lead time.
- False positives and pages without useful action.
- Notification delivery success and acknowledgement latency.
- Count of independently confirmed incidents lacking matching alerts.
- Finding completion rate and overdue findings count.

Do not set a 100% coverage target if incident definitions or telemetry are incomplete. Clearly state the sample, timeframe, service scope, and measurement limits. For rare failure modes, combine real incidents with fault injection and replay.

### Periodically Re-Checking Assumptions

Rules can lose validity when:

- Service architecture or dependencies change.
- Traffic profiles shift.
- SLOs are adjusted.
- Labels or metric instrumentation change.
- Team ownership or routing changes.
- Monitoring backends change retention, scrape intervals, or evaluation intervals.

Embed rule reviews into post-incident workflows, major change reviews, and scheduled audits. Every critical rule should have an owner responsible for confirming its objective, data, and runbook remain accurate.

## 14. Common Pitfalls

- Reviewing only fired alerts: misses the exact incidents that had no alerts. Start from independent incident records.
- Labeling every incident a false negative: check rule scope and conditions before classifying.
- Inspecting only Prometheus expressions: ignores routing, inhibition, silences, receivers, and escalation.
- Tuning thresholds blindly: telemetry, SLIs, or labels may be the real root cause.
- Inferring past behavior from current configs: rules and metrics may have changed since the outage; inspect versions active at the time.
- Computing coverage from alert counts: denominator must be reviewed eligible incidents.
- Treating absence of alerts as true negative: may reflect missing telemetry or unconfirmed incidents.
- Ignoring low-traffic failure modes: ratios and traffic floors can hide errors on critical endpoints.
- Skipping tests on inhibition and silences: alerts may fire without ever notifying.
- Increasing sensitivity without tracking page load: fixing false negatives can trigger false positives and on-call burnout.
- Leaving findings unowned: reviews end yet gaps remain open.
- Skipping regression tests: the same failure mode gets missed again after a refactor.

## 15. Missed Incident Review Checklist

### Confirming the Incident

- [ ] Incident has independent evidence and reliable timestamps.
- [ ] User impact, service, region, tenant, and SLI/SLO/SLA are identified.
- [ ] Expected detecting rule is identified using configuration active at incident time.
- [ ] Rule scope and firing conditions are documented.

### Timeline Reconstruction and Gap Classification

- [ ] Timestamps cover impact, metric, scrape, evaluation, pending, firing, and notification.
- [ ] Instrumentation and source data have been checked.
- [ ] PromQL, labels, threshold, window, and pending duration have been checked.
- [ ] Alertmanager routes, grouping, inhibition, and silences have been checked.
- [ ] Receiver, provider delivery, and acknowledgement have been checked.
- [ ] Detection miss, notification miss, and response gap are cleanly separated.

### Improvement and Verification

- [ ] Findings identify systemic causes and evidence.
- [ ] Actions have an owner, priority, and due date.
- [ ] Regression tests exist for the incident or corresponding fault mode.
- [ ] Routing and delivery were tested with a safe receiver.
- [ ] Observe/canary phase ran after the change.
- [ ] Coverage, miss rate, and detection delay were re-measured.
- [ ] Runbook and ownership were updated.

## 16. Self-Check

**Scenario A:** Confirmed incident; dashboards show an SLO breach. Prometheus has no alert instance and the source metric has no samples during that period. What failure is this?

Expected answer: first and foremost a telemetry/instrumentation gap. There is insufficient evidence to conclude PromQL is wrong because the rule lacked input data. Investigate scrape, exporter, and instrumentation.

**Scenario B:** Alert fired in Prometheus yet no page was sent; Alertmanager shows the alert was inhibited. Is this a rule false negative?

Expected answer: not a rule detection false negative. It is a notification/suppression miss if inhibition hid a needed alert. It remains a gap in the alerting system requiring fixes to matchers or `equal` labels.

**Scenario C:** Service-wide error ratio stays below threshold while one region suffers nearly total errors. What should be checked?

Expected answer: aggregation and regional breakdown, traffic distribution, failure-domain SLIs, and synthetic signals. Global aggregation can conceal a failing region.

**Scenario D:** After lowering thresholds, coverage improves yet false pages spike. Can the improvement be considered successful?

Expected answer: not yet. Balance coverage, detection delay, and page actionability; review baselines, windows, traffic floors, SLIs, and severity classification, then retest with both positive incidents and normal-state cases.

## Conclusion

Evaluating missed detections must begin from independently confirmed incidents, construct a timeline, and trace the entire path from metrics to responders. Separate data failures, rule errors, routing/suppression faults, delivery issues, and response gaps. Use eligible incident sets, replays, and regression tests to prove changes improve coverage and detection delay without creating uncontrolled page noise. Every finding requires an owner, action, and completion evidence so the same failure mode is not missed again.
