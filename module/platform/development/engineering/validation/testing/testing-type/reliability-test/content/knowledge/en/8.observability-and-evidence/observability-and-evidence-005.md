# Verifying Alerts Accurately Reflect Ongoing Incidents

## Objectives

A monitoring system can generate vast numbers of alerts yet still miss critical incidents. Alerts may fire before users are impacted, fail to fire when business journeys have already failed, repeat continuously for the same issue, or remain firing after the service has recovered. Therefore, reliability testing must verify that alerts reflect actual conditions, arrive early enough, reach the right recipients, and resolve when incident conditions end.

This lesson belongs to the **Observability and Evidence** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It focuses on testing alert quality across dependency failures, overload, long-running tests, fault injection, and failover. Learners will connect alerts to SLIs/SLOs, verify signal pipelines, evaluate false positives and false negatives, and gather evidence proving alerts support real incident detection.

## 1. Good Alerts Must Reflect Meaningful Impact

An alert is a signal indicating a condition requiring attention or action has occurred. It is typically generated from metrics, logs, traces, events, or synthetic checks. An alert alone does not prove the whole service is down; it indicates a rule satisfied its configured condition.

Distinguish:

- **Anomalous metric:** a measurement outside its normal band, such as higher CPU or high active connections.
- **Alert:** the system evaluates that a condition breached a threshold or violated a rule over a defined window.
- **Incident:** an actual situation impacting the service, users, data, or operations that requires handling.
- **Notification:** delivery of the alert to a recipient or channel, such as on-call, a ticket, or an operations channel.

High CPU can be a useful warning if it reduces capacity or degrades latency; however, high CPU under rising load while throughput, latency, and error ratio stay on target may not justify waking an on-call engineer. Conversely, low CPU does not mean the service is healthy if requests are timing out on the database or network.

A quality alert should answer:

1. **What is wrong?** State the violated symptom or condition.
2. **Who or what is affected?** Which service, journey, tenant, region, or dependency?
3. **How urgent is it?** Does it require immediate paging or just monitoring?
4. **What should happen next?** Is there a clear runbook, verification step, or owner?
5. **Where is the evidence?** Are metrics, logs, traces, or dashboard links attached for verification?

The goal is not to maximize alert volume. The goal is to detect meaningful issues with appropriate latency and help recipients make sound decisions.

## 2. Connecting Alerts to SLIs, SLOs, and User Journeys

An **SLI (Service Level Indicator)** measures service quality. An **SLO (Service Level Objective)** is the target set for an SLI over a defined scope and window. Alerts should reflect whether the service is failing or at risk of failing its objectives rather than relying solely on isolated infrastructure metrics.

Example for an ordering journey:

- Request SLI: ratio of valid order creation requests completing accurately.
- Task SLI: ratio of payment confirmation tasks completing within deadline.
- Journey SLI: ratio of buyers receiving order confirmation within the time limit.
- SLO: target success rate or latency across the agreed window.

If an API returns HTTP 202 while payment tasks get stuck, an alert watching only 2xx rates will miss the impact. Task-level or journey-level signals are required to confirm whether work actually completed.

### Choosing Impact-Oriented Signals

| Signal | What It Can Indicate | Verification Question |
|---|---|---|
| Request error ratio | API fails to complete valid requests | Does the error impact users or only reflect invalid input? |
| p95/p99 latency | A subset of requests is slow | Are percentiles and sample counts statistically reliable? |
| Journey success ratio | Users fail to achieve their goal | Was the final outcome recorded accurately? |
| Task completion/age | Background work misses deadlines | Are tasks pending or failed? |
| Queue backlog | Processing rate lags behind intake | Is queue depth or message age the critical signal? |
| Dependency timeout | Dependency is slow or unavailable | Are symptoms visible on journeys calling the dependency? |
| Replication lag | Data may be insufficiently fresh | Does lag exceed business limits? |
| Data invariant violation | Data or business side effects are wrong | Is the discrepancy verified or only suspected? |

Not every SLI needs a separate alert. Combine signals to produce stronger alerts. For instance, high CPU paired with rising p99 latency and falling success ratio is stronger evidence than high CPU alone.

### Symptom-Based vs. Cause-Oriented Alerts

- **Symptom-based alert:** detects what users or the business experience, such as rising journey failure rates.
- **Cause-oriented alert:** detects potential technical causes, such as a nearly exhausted database connection pool or dependency timeouts.

Symptom-based alerts are generally suited to paging on-call responders because they tie to user impact. Cause-oriented alerts aid early diagnosis and can route to component owners. Link the two so responders know both the impact and where to investigate without generating duplicate notifications for one incident.

## 3. Alert Attributes to Verify

An alert rule is more than a metric and a threshold. Verify all of these attributes:

| Attribute | Details to Define |
|---|---|
| Name and description | State symptom, service, and violated condition |
| Signal source | Which metric, log, trace, event, or synthetic check is used |
| Scope | Service, endpoint, region, tenant, or dependency |
| Trigger condition | Expression, threshold, and denominator handling |
| Evaluation interval | Frequency at which the rule is evaluated |
| Pending/for duration | How long the condition must persist before firing |
| Severity | Impact level and expected response time |
| Owner/route | Responsible team or person |
| Runbook | Initial verification and mitigation steps |
| Dashboard/evidence | Linked metric, log, and trace sources |
| Grouping/dedup | How related events with a shared cause are grouped |
| Recovery/resolution | Condition under which the alert resolves |
| No-data behavior | Handling when the signal drops out or lacks samples |
| Maintenance/silence | Rules for controlled notification suppression |

A firing alert with no owner or next action creates toil without aiding incident resolution. Conversely, an alert with clear content, accurate severity, and a relevant runbook shortens detection and diagnosis time.

### Severity Should Be Based on Impact

Classify severity by impact:

- **Critical:** critical functions disrupted broadly, data at risk of loss/corruption, or severe SLO violation; requires paging on-call.
- **High:** a key journey degraded significantly or error budget burning fast; requires prompt procedural response.
- **Warning:** anomalies observed without major confirmed impact; monitor or file follow-up work.
- **Info:** contextual event requiring no urgent action.

Exact severity names vary by organization. What matters is clear criteria, owners, and response times. Never mark every alert Critical just to guarantee attention.

## 4. Setting Reasonable Thresholds and Trigger Windows

Alert thresholds must derive from SLOs, baselines, metric distributions, and impact severity. Overly sensitive thresholds cause false positives; overly wide thresholds or long pending durations cause false negatives or late detection.

### Static vs. Dynamic Thresholds

- **Static threshold:** a fixed value, such as queue age exceeding 60 seconds.
- **Dynamic threshold:** compares against baselines, seasonality, or behavioral models over time.
- **SLO-based threshold:** detects error rates or error budget burn rates exceeding limits.
- **Composite threshold:** requires multiple conditions simultaneously, such as rising latency and falling success ratio.

Static thresholds are easy to understand and test but may struggle when traffic varies hourly. Dynamic thresholds adapt better but depend on baseline quality and can skew if training data includes prolonged incidents. Test both under normal and abnormal workloads.

### Pending Duration and Evaluation Interval

A rule might evaluate every 30 seconds and fire only if the condition holds continuously for 2 minutes. This filters brief spikes while lengthening detection time.

Total detection time can comprise:

\[
T_{\text{detect}} =
T_{\text{data}} + T_{\text{evaluation}} + T_{\text{pending}} + T_{\text{routing}}
\]

Where:

- \(T_{\text{data}}\): time for the metric/event to appear in the observability system.
- \(T_{\text{evaluation}}\): wait latency until the next rule evaluation.
- \(T_{\text{pending}}\): duration the condition must persist.
- \(T_{\text{routing}}\): time to deliver notifications to recipients.

This is a breakdown for analysis, not a guarantee that all systems behave identically. Measure actual timestamps from incident start until the responder receives the notification.

### Choosing Risk-Based Thresholds

Illustrative examples:

- p99 latency exceeds 2 seconds for 3 minutes and success ratio drops below target: High alert.
- Queue age for payment tasks exceeds business deadline: High or Critical depending on impact.
- CPU over 85% for 10 minutes while SLIs remain green: Warning to watch capacity.
- Confirmed transactions violate data invariants: alert under data procedures immediately without waiting a long window if impact is severe.

Thresholds must be confirmed with service owners. Do not copy example numbers as production defaults.

## 5. Testing Accuracy: False Positives and False Negatives

Two critical alert quality defects are false alarms and missed detections.

### False Positives

A false positive occurs when an alert fires even though the incident condition or impact it describes did not actually happen.

Examples:

- CPU rises during a scheduled batch job while latency and SLIs stay normal.
- A metric reset upon instance restart causes error rate miscalculation.
- A low-traffic tenant swings error ratio sharply from a single request.
- Delayed dashboard data keeps an alert firing after the service recovered.
- An optional branch times out while the alert treats the entire journey as failed.

Impact: responders waste time investigating, alert fatigue rises, and critical alerts risk being ignored.

### False Negatives

A false negative occurs when a real incident exists yet the alert fails to fire, fires too late, or routes to the wrong recipient.

Examples:

- API returns 2xx while background tasks fail to complete.
- One tenant cohort is impacted while system-wide aggregate metrics hide the failure.
- Error ratio looks low due to low traffic even though all critical transactions fail.
- Telemetry pipeline drops data and the system treats “no samples” as “zero errors.”
- Queue age climbs while alerts watch only queue depth.
- Alert routes to the wrong team or notification delivery fails so nobody receives it.

Impact: incidents drag on, users suffer longer disruption, and SLOs burn without timely action.

### Evaluation Matrix

| Reality | Alert | Result |
|---|---|---|
| Incident active | Fired accurately | True positive |
| No incident | Did not fire | True negative |
| No incident | Fired | False positive |
| Incident active | Did not fire or fired too late | False negative |

You cannot evaluate false positives/negatives solely from alert counts. Ground truth is required: when faults were injected, whether test journeys failed, whether data skewed, and how operators confirmed impact.

## 6. Testing the Entire Pipeline from Signal to Recipient

An alert can be properly defined yet still fail to reach responders. Test the end-to-end pipeline:

~~~text
Incident / anomalous condition
          |
          v
Metric, log, trace, or event
          |
          v
Collection and ingestion
          |
          v
Rule evaluation
          |
          v
Alert state: pending / firing
          |
          v
Grouping, dedup, inhibition
          |
          v
Routing by severity and owner
          |
          v
Notification channel
          |
          v
Responder receives and acknowledges
          |
          v
Investigation / mitigation / resolved
~~~

Checkpoints to verify:

1. The incident emits accurate signals at the source.
2. Collectors or agents gather signals completely.
3. Ingestion pipelines do not drop or excessively delay data.
4. Rules evaluate correct metrics, labels, and windows.
5. State transitions across pending/firing/resolved work properly.
6. Grouping and dedup do not merge unrelated incidents.
7. Inhibition does not suppress critical alerts.
8. Routing selects the right team, severity, and channel.
9. Notifications are sent, received, and acknowledged.
10. Runbooks and evidence links are accessible.

If an alert fires in the dashboard yet notifications never reach on-call, the test fails end-to-end alerting goals. If notifications arrive without enough context to locate the affected service or region, alert quality still falls short.

## 7. Grouping, Deduplication, Inhibition, and Flapping

One incident can trigger hundreds of alerts across instances or dependencies. Systems must group related signals without hiding independent problems.

### Grouping

Grouping bundles alerts sharing attributes such as service, region, or incident. Verify:

- Are instances from the same incident grouped sensibly?
- Are two tenants or regions with independent incidents kept from collapsing into one alert?
- Do per-instance details remain accessible?
- Is the grouping key too broad or too granular?

### Deduplication

Deduplication avoids repeatedly sending notifications for the same alert within an interval. Verify:

- Alerts with the same fingerprint update rather than spawning endless new notifications.
- A new incident with a different fingerprint still notifies.
- Severity or impact scope changes trigger proper updates.
- Updates are not lost due to overly broad deduplication.

### Inhibition

Inhibition temporarily suppresses lower-level alerts when a causal or higher-level alert is firing. For example, if an entire region loses connectivity, hundreds of unreachable-instance alerts may be suppressed.

Tests must verify:

- The higher-level alert actually exists before suppressing secondary alerts.
- When the higher-level alert resolves, surviving secondary alerts resurface if conditions still hold.
- Independent symptoms are not suppressed merely for sharing a service label.
- Critical data or security alerts with distinct significance are not suppressed.

### Flapping

Flapping occurs when a condition repeatedly crosses above and below threshold, cycling alerts through pending/firing/resolved. Hysteresis, pending durations, or distinct enter/exit thresholds reduce oscillation.

However, do not over-smooth to the point of delaying alerts. Test with oscillating signal series around thresholds and measure state transitions, detection delay, and resolution time.

## 8. Testing Alerts Under Telemetry Loss or Incomplete Data

No data does not mean no incident. A stopped exporter, disconnected collector, failed scrape, or backed-up log pipeline can make dashboards look quiet while the system goes unobserved.

Distinguish:

- **Zero value:** measurement source has data and the true value is zero.
- **No data:** zero samples within the window.
- **Stale data:** latest sample is too old.
- **Collection failure:** collector or exporter failed to retrieve data.
- **Pipeline delay:** data exists but arrives late.
- **Partial telemetry:** only some instances or regions are observed.

A rule like “no errors in 5 minutes” must not count as healthy if the source metric stopped updating. Maintain dedicated telemetry health or freshness alerts for critical signals.

### Scenarios to Test

- Stop an exporter while keeping the service running.
- Block collector connectivity to one instance.
- Delay ingestion.
- Drop logs while metrics continue.
- Lose metrics from one region.
- Emit counter resets or skewed timestamps.
- Lower trace sampling while faults target a specific request cohort.

Pass when the pipeline detects observability gaps, alerts do not interpret no-data as success, and reports indicate which scope lacks sufficient evidence.

## 9. Designing Alert Test Scenarios by Failure Type

Each scenario should state a hypothesis, preconditions, fault injection method, expected signals, detection time, notifications, and resolution criteria.

### Scenario A: Dependency Fail-Slow

**Hypothesis:** when the database or payment service slows down, alerts detect journey impact before prolonged user disruption.

- Record baselines for dependency latency, API p99, error ratio, and journey success.
- Inject controlled latency on a share of requests.
- Track when dependency metrics cross thresholds.
- Verify symptom alerts fire when SLIs degrade.
- Verify notifications reach the right owner with runbook links.
- Remove fault and confirm alerts resolve after signals recover.

**Evidence:** fault markers, latency histograms, journey events, alert state timeline, and notification receipts.

### Scenario B: Overload and Queue Backlog

**Hypothesis:** alerts detect backlogs and threatened task deadlines before widespread deadline breaches.

- Raise enqueue rate above completion rate in a controlled manner.
- Monitor queue depth, queue age, worker saturation, and task completion.
- Verify alerts evaluate message age and deadlines rather than message count alone.
- Reduce load and observe backlog drain.
- Verify alerts do not resolve merely because enqueue rate drops while old tasks remain overdue.

**Evidence:** enqueue/completion rates, queue age, task IDs, alert timeline, and processing outcomes.

### Scenario C: Fail-Stop and Failover

**Hypothesis:** when an instance or node stops, alerts detect capacity loss, route to the proper owner, and clear after recovery.

- Stop one instance within test scope.
- Verify proper relationship between instance alerts and service-impact alerts.
- Confirm grouping avoids duplicate notifications for the same incident.
- Execute scripted failover or replacement instance startup.
- Verify alerts resolve only after health, SLIs, and business journeys meet criteria.

**Evidence:** instance events, health status, traffic distribution, service SLIs, and notification receipts.

### Scenario D: Bad Data Despite Successful Responses

**Hypothesis:** alerts catch data invariant violations even when APIs return success codes.

- Create test data violating a defined invariant.
- Verify validation or reconciliation detects the discrepancy.
- Confirm alerts state data type, scope, and evidence source.
- Confirm bad records are quarantined or routed to remediation.
- Restore test data and verify clear alert resolution.

**Evidence:** test record IDs, invariant checks, audit logs, reconciliation results, and alert states.

### Scenario E: Telemetry Loss

**Hypothesis:** the system distinguishes “no errors” from “no observability data.”

- Stop an exporter or disrupt collection in the test environment.
- Keep business workload active.
- Verify telemetry freshness/collection failure alerts fire.
- Verify service alerts do not auto-resolve simply because metrics stop reporting samples.
- Restore the collector and confirm fresh data resumes.

**Evidence:** collector logs, scrape status, last sample timestamp, alert states, and notifications.

## 10. Evaluating Detection Time and Response Quality

An accurate alert arriving too late may still fail requirements. Measure these milestones:

- **T0:** incident or fault starts.
- **T1:** first signal appears at source.
- **T2:** data is ingested and queryable.
- **T3:** rule transitions to pending.
- **T4:** alert transitions to firing.
- **T5:** notification is sent.
- **T6:** responder receives and acknowledges.
- **T7:** mitigation action starts.
- **T8:** service recovers per business criteria.
- **T9:** alert resolves and incident closes per process.

From these milestones, measure:

\[
MTTD = T_4 - T_0
\]

MTTD (Mean Time To Detect) is the duration from incident start until system detection per chosen definition. You can also measure notification delay \(T_5 - T_4\), acknowledgement delay \(T_6 - T_5\), and time to recovery \(T_8 - T_0\).

Define exactly which milestone is used in reporting. Some organizations mark detection when the alert fires; others when on-call receives the notification. Never compare MTTD across teams using different definitions.

### Alerts Must Arrive Before Impact Exceeds Limits

An alert might fire after an SLO is already breached. This remains useful for incident response, though insufficient for predictive or early warning.

For instance, climbing queue age can indicate tasks will miss deadlines in minutes. If an alert fires only after tasks are already overdue, consider adding backlog growth rates or estimated drain time signals. Early warnings must be tested against rising workload trends and recovery conditions to avoid overly sensitive predictions.

## 11. Verifying Routing, Ownership, and Runbooks

Alerts must reach people capable of acting. Misrouting slows responses even when rules are accurate.

Verify:

- Are service/region/team labels accurate?
- Does severity map to the right channel and on-call rotation?
- Is the current owner still responsible for that dependency?
- Do notification channels receive test messages?
- Does escalation trigger if unacknowledged?
- Is the runbook accessible while the system is degraded?
- Does the runbook state how to verify symptoms and perform safe mitigations?
- Do dashboard links preserve filters for service, region, and alert fingerprint?

Do not include secrets or sensitive info in alert payloads. Provide enough information for initial triage without exposing user data.

### Minimum Notification Content

A useful notification typically includes:

- Alert name and firing/resolved state.
- Severity and start timestamp.
- Affected service, environment, region, or component.
- Current symptom and threshold.
- Related SLI/SLO if applicable.
- Links to dashboard, log/trace queries, and runbook.
- Alert fingerprint or incident correlation ID.

Avoid stuffing unrelated metrics into notifications. Recipients need to see impact, scope, and the first verification step.

## 12. Verifying Resolution Conditions and Alert Lifecycle

An alert must not only fire properly but also clear properly. Alerts can stay firing post-recovery due to long aggregation windows, stale data, or poor no-data handling.

Determine:

- What condition transitions the alert to resolved?
- Are consecutive healthy signals across multiple windows required?
- When data disappears, is the state resolved, no-data, or unknown?
- If the issue recurs shortly after resolution, does it open a new alert or update the same incident?
- Are resolved notifications sent to the same recipients who received firing notifications?
- Are state transitions and firing durations recorded?

Never resolve merely because a metric stops arriving. If the data source is lost, the proper state may be unknown or telemetry failure.

### Hysteresis and Recovery Thresholds

Use distinct trigger and recovery thresholds to prevent flapping. For example, open when queue age exceeds 60 seconds, but resolve only when queue age stays below 30 seconds long enough.

Trigger and recovery values must fit business behavior. Too high leaves alerts open after impact ends; too low resolves prematurely while backlogs or overdue tasks persist.

### Verifying Post-Recovery State

For service-level alerts, combine:

- Metrics back within threshold.
- Request/task/journey ratios meeting SLIs.
- Backlogs and task ages drained.
- Data reconciled.
- Dependencies and instances healthy.
- Telemetry actively updating.

A CPU alert may resolve when CPU drops, yet the business incident may remain ongoing. Distinguish individual alert states from overall incident state.

## 13. Managing Alert Fatigue and Non-Actionable Alerts

Alert fatigue occurs when responders receive excessive low-value, repetitive, or non-actionable alerts, causing critical alerts to be missed.

Symptoms:

- Multiple alerts describing the same incident.
- Alerts firing frequently with no action taken.
- Severity set too high relative to impact.
- Alerts oscillating between resolved and firing.
- Alerts lacking owners or runbooks.
- Responders routinely silencing noisy rules.
- Notifications sent to unrelated teams.

Remediation:

1. Prioritize alerts by user impact and SLOs.
2. Consolidate signals sharing a root cause while retaining per-component detail.
3. Separate paging alerts from ticket-only alerts.
4. Remove duplicate or non-actionable rules.
5. Tune thresholds, pending durations, and hysteresis using data.
6. Track false positive rates, acknowledgements, and post-alert actions.
7. Periodically review alerts that never fire or lack owners.

Silences and maintenance windows must specify scope, owner, reason, and expiration. Never use long-term silences to hide broken alerts. When maintenance windows end, verify rules re-enable and observability data flows.

## 14. Designing a Repeatable Alert Test Suite

An alert test case should follow a clear structure:

~~~text
ID: OBS-ALERT-01
Objective: Verify alert detects order journey degradation.
Preconditions:
  - Metrics pipeline operational.
  - Workload and baseline recorded.
  - Alert rule, route, and runbook configured.
Fault:
  - Inject controlled failure in payment dependency.
Expected Signals:
  - Dependency latency/timeouts rise.
  - Journey success ratio drops.
Expectations:
  - Alert enters pending then firing within detection budget.
  - Severity and owner are correct.
  - Notification arrives in intended channel.
  - Dashboard and runbook are accessible.
Recovery:
  - Remove fault and verify SLIs recover.
  - Alert resolves per defined condition.
Evidence:
  - Fault markers, metrics, alert timeline, notification receipt.
~~~

### Test Matrix

| Case | Actual State | Alert Expectation | Evaluation Goal |
|---|---|---|---|
| Normal load | SLIs green, no fault | Do not fire | False positives |
| Brief spike | Fluctuation without SLO impact | Do not page or warning only per design | Pending/hysteresis |
| Dependency fail-slow | Latency and journey degrade | Timely alert | Detection delay |
| Dependency fail-stop | Requests/tasks fail | Proper alert and route | Coverage and severity |
| Queue buildup | Task age nears deadline | Early risk-based alert | Predictive utility |
| Bad data | Invariant violated | Data alert | False negatives behind 2xx APIs |
| Telemetry loss | No fresh samples | Observability alert | No-data handling |
| Fault removed | SLIs and data recover | Alert resolved | Recovery logic |
| Recurring issue | Condition re-triggers | Proper grouping/dedup | Flapping and duplicates |
| Two independent issues | Two services/regions fail separately | Two distinct alerts/incidents | Grouping does not mask |

Do not run only alert-triggering cases. Run normal-state and minor-jitter cases to verify alerts are not overly sensitive.

## 15. Collecting Evidence and Pass/Fail Criteria

Conclusions about alert quality must trace from test incidents to actual notifications.

### Evidence to Archive

- Experiment ID, fault ID, and start/end timestamps.
- Baseline and workload profiles.
- Metrics, logs, traces, or events serving as ground truth.
- Alert rule version and routing configuration.
- Alert state transitions: inactive, pending, firing, resolved, or equivalent states.
- Timestamps for collection, evaluation, and notification steps.
- Severity, owner, grouping key, and fingerprint.
- Proof of notification sent and received.
- Acknowledgement or mitigation actions if within test scope.
- Recovery outcomes and resolution reason.
- False positives, false negatives, or telemetry gaps.

### Sample Pass Criteria

A scenario passes when:

1. Source signals accurately reflect injected events.
2. Alert rules classify conditions and scope accurately.
3. Time from fault to firing meets defined bounds.
4. Severity, owner, and routing are accurate.
5. Notifications reach intended channels and recipients.
6. Alerts carry sufficient context, dashboards, and runbooks.
7. Grouping/dedup neither masks independent incidents nor spams duplicates.
8. Telemetry loss is distinguished from healthy states.
9. Alerts resolve only after recovery criteria are verified.
10. Normal cases do not generate false positives above acceptable limits.

If an alert fires properly yet notifications miss on-call, end-to-end testing fails. If notifications arrive without evidence or ownership, quality also fails. Reports should record individual criteria rather than a single generic PASS.

## 16. Common Mistakes

**Alerting solely on high CPU or memory.** Resource metrics do not always reflect user impact. Correlate them with SLIs, latency, and saturation.

**Relying solely on HTTP status.** APIs can return 2xx while tasks or journeys fail. Track final outcomes.

**Setting thresholds without considering denominators.** One error out of 5 requests is 20%, whereas one out of 100,000 has different meaning. Consider sample count, impact, and transaction type.

**Treating no-data as zero.** Telemetry loss can hide incidents. Maintain dedicated freshness and collection health rules.

**Excessively long pending durations.** Alerts may detect issues only after major SLO breaches. Measure detection delay per scenario.

**Overly broad grouping.** Two independent incidents can merge, losing distinct owners or scopes. Test grouping keys across multiple regions/tenants.

**Dedup hiding important updates.** Severity or impact scope can escalate without triggering updated notifications. Test updates on active firing alerts.

**Resolving when metrics vanish.** Disappearing data does not prove recovery. Distinguish resolved from unknown/no-data.

**Skipping routing and acknowledgement checks.** Dashboard firing does not guarantee responders received the alert. Test the full pipeline.

**Missing runbooks or owners.** Non-actionable alerts inflate resolution times. Bind clear responsibility and instructions.

**Testing only during faults.** Skipping normal-state checks hides false positives and flapping.

## 17. Alert Verification Checklist

- [ ] Alerts tie to meaningful business impact or SLIs/SLOs.
- [ ] Anomalous signals, alerts, and incidents are distinguished.
- [ ] Metric/log/trace/event sources and scope are defined.
- [ ] Thresholds, evaluation intervals, and pending durations are justified.
- [ ] Severity criteria, owner, routing, and runbook exist.
- [ ] False positives and false negatives tested against ground truth.
- [ ] Grouping, deduplication, inhibition, and flapping tested.
- [ ] No-data, stale data, and collection failures are distinguished.
- [ ] Notifications reach the right channel with sufficient context.
- [ ] Alert resolution relies on verified recovery evidence.
- [ ] Detection delay and notification delay measured.
- [ ] Normal, dependency fault, overload, fail-stop, bad data, and telemetry-loss scenarios covered.
- [ ] Evidence includes fault markers, alert timeline, notifications, and SLIs.
- [ ] Non-actionable alerts reviewed for removal or tuning.
- [ ] Silences/maintenance windows have owners, reasons, and expirations.

Verifying that alerts accurately reflect ongoing incidents confirms the entire chain from signal to responder. When alerts align with impact, have measured detection delays, separate no-data from healthy states, and resolve only after verified recovery, observability becomes reliable evidence for operations and reliability testing.
