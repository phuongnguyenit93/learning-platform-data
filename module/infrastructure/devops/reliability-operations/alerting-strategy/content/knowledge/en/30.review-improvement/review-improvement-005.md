# Measuring Detection and Confirmation Time by Incident Type

An alert may fire quickly once a metric crosses a threshold and still detect customer impact late. A page may be dispatched on time yet sit in a notification queue, or reach an on-call device without anyone taking ownership. Measuring only a single aggregate number like MTTD or MTTA leaves operations teams guessing whether to improve rules, delivery paths, or on-call procedures.

In `DEVOPS_ALERTING_STRATEGY`, alerts must reflect service health, SLOs, and user impact. Therefore, detection and confirmation times must be measured by incident type, with clearly defined start and end timestamps. Availability, latency, saturation, and dependency incidents begin differently; applying the same start-time rule across all of them makes comparisons across groups unfair.

After this lesson, learners can:

- Distinguish detection time, notification dispatch, delivery, acknowledgement, incident confirmation, mitigation start, and recovery.
- Choose the appropriate start timestamp for each incident type.
- Design an event timeline with timestamps, data sources, and identifiers for reliable metric calculation.
- Set detection and acknowledgement targets by severity, SLO, and customer impact.
- Analyze medians, percentiles, target attainment rates, and unacknowledged cases.
- Use measurement results to improve thresholds, grouping, routing, runbooks, and on-call readiness.

## 1. Clearly Defining Time Intervals

An incident passes through multiple milestones. Keep them separate so bottlenecks can be isolated to observation, rule evaluation, notification delivery, or human response.

| Metric | Formula | Meaning |
|---|---|---|
| **Time to Detect (TTD/MTTD)** | `first_valid_detection_at - impact_started_at` | Time from impact onset until the system produces a valid detection |
| **Alert Evaluation Delay** | `alert_fired_at - first_signal_observed_at` | Time from first observable signal until the rule transitions to firing |
| **Notification Delivery Time** | `notification_delivered_at - alert_fired_at` | Time to deliver the alert to the receiver or target device |
| **Time to Acknowledge (TTA/MTTA)** | `acknowledged_at - notification_delivered_at` | Time from page delivery until an on-call responder accepts ownership |
| **Time to Confirm** | `incident_confirmed_at - acknowledged_at` | Time from acknowledgement until the responder confirms incident type, scope, and impact |
| **Time to Mitigate** | `mitigation_started_at - impact_started_at` | Time from impact onset to the first action reducing impact |
| **Time to Restore** | `customer_impact_ended_at - impact_started_at` | Time from impact onset until customer impact ends |
| **Time to Resolve** | `incident_resolved_at - impact_started_at` | Time until the incident is verified and closed per process |

Organizations may define MTTD/MTTA slightly differently. In this lesson, TTD measures up to the first valid detection; TTA runs from notification delivery to human ownership acceptance. If the system lacks delivery receipts, send time may substitute as a fallback, provided it is marked as a proxy and never mixed with receipt-backed data.

`Acknowledge` does not mean opening an email, glancing at a dashboard, or pressing any random button. It must signify that a person or on-call role accepted ownership of handling the issue. `Confirm` is the triage step confirming the signal is a real incident and identifying its type, scope, and impact. These two milestones differ: a responder may acknowledge a page within seconds yet need additional minutes to confirm whether the fault lies in the application or a dependency.

Never use `incident_created_at` as the impact start milestone if the outage existed earlier. Incident creation time depends on workflow; impact start time must rely on evidence from SLIs, synthetic checks, telemetry, or business records.

## 2. Choosing Start Timestamps by Incident Type

`impact_started_at` must reflect when the service or customers began suffering impact. You can record `cause_started_at` separately to track when the underlying technical fault began. These two timestamps do not always coincide: a node can experience resource pressure before API latency breaches the SLO.

| Incident Type | Recommended Impact Start Milestone | Suitable Detection Signals | Key Considerations |
|---|---|---|---|
| Availability | First eligible request failing persistently or synthetic journey failing criteria | Availability SLI, probes, health checks, request success rate | Separate single-probe blips from meaningful window/sample breaches |
| Error rate | First time a valid evaluation window breaches the defined error threshold | Error ratio, SLO burn rate, error codes by service/region | Track request volume; high ratios on tiny traffic do not equal high-load outages |
| Latency | First time the latency SLI breaches target over the agreed window | Histograms, p95/p99, synthetic transactions | Match exact percentile, request class, and user journey; do not compare mismatched metrics |
| Saturation/capacity | Record separately when resources cross risk thresholds and when service impact begins | CPU throttling, memory pressure, disk forecasts, connection pools, queue age | Capacity warnings often precede impact; do not count them as customer impact without evidence |
| Dependency failure | When the dependent service begins suffering impact, plus when the dependency itself failed | Timeouts, connection errors, dependency SLIs, traces, error budgets | An unhealthy dependency may not cause impact if caching, retries, or failover hold |
| Region/network impairment | When requests or journeys in that region start failing or degrading | Regional SLIs, synthetic probes, edge/network telemetry | Do not use network alert firing time as customer impact onset if lag exists |
| Queue/backlog | When message age or processing time exceeds business targets | Queue age, consumer lag, throughput, deadline misses | Queue depth can grow legitimately; message age or SLA reflects impact better |
| Telemetry/alert pipeline | When the system misses a heartbeat, scrape, or delivery heartbeat per policy | Freshness, missing samples, delivery queues, receiver probes | This is an observability/alerting outage; track separately from service outages it could hide |

For every type, record the source of the start timestamp and confidence level. When exact impact onset cannot be determined, use the earliest evidence-backed timestamp, attach `start_time_quality` such as `measured`, `estimated`, or `unknown`, and never present estimates as exact measurements.

## 3. Determining Acknowledge and Confirm Milestones

The handling path typically crosses multiple systems: rule evaluator, Alertmanager or alerting platform, contact point, notification provider, responder device, and incident platform. Store timestamps at each hop so delivery delays are not blamed on responders.

A practical convention:

1. `alert_fired_at`: rule transitions to firing.
2. `notification_sent_at`: system begins dispatching notification to the receiver.
3. `notification_delivered_at`: receiver or provider confirms delivery to a supported destination.
4. `acknowledged_at`: responder accepts responsibility via an authenticated acknowledgement action.
5. `incident_confirmed_at`: responder confirms the incident is real, classifies it, and scopes initial impact.
6. `owner_assigned_at`: incident has an accountable primary owner, if tracked separately.

If a notification provider merely returns HTTP 2xx upon accepting a send request, do not treat that as proof the responder received the page. Name it accurately as `provider_accepted_at` or `notification_accepted_at`. Use `notification_delivered_at` only when backed by reliable channel receipts.

When one incident receives multiple alerts, calculate TTD from the first valid signal tied to impact while retaining the list of contributing alerts. Measure TTA on pages/work items requiring human ownership; do not count multiple acknowledgements within the same incident as independent incidents. If multiple teams must respond in parallel, you can also measure TTA per team assignment.

## 4. Classifying Incidents Consistently

To compare by type, the taxonomy needs stable definitions and labeling rules. Do not let whoever closes an incident pick a category arbitrarily from an alert name when cause and impact differ.

An incident record can carry:

- `primary_type`: main impact category, such as `availability`, `latency`, `error_rate`, `saturation`, `dependency`, `region`, `queue`, or `telemetry`.
- `cause_type`: confirmed technical cause, such as `network`, `database`, `deployment`, `capacity`, or `configuration`.
- `severity`: level reflecting user impact and required response time, not just metric type.
- `affected_services`, `regions`, `journeys`, and safely aggregated `customer_scope`.
- `detection_source`: rule, synthetic probe, user report, support ticket, or external system.

For example, a database timeout might have `cause_type=database`, while if customers cannot complete checkout, `primary_type=availability` or `error_rate` depending on taxonomy. Keeping both lets you evaluate impact detection and root-cause detection without mixing the two goals.

## 5. Designing an Auditable Event Timeline

A timeline record should retain identifiers, source timestamps, ingest timestamps, actors, and data sources. The schema below illustrates key fields:

```yaml
incident_id: INC-4821
primary_type: availability
cause_type: database
severity: page
service: checkout
region: region-a
time_quality:
  impact_started_at: measured
  cause_started_at: measured
timeline:
  cause_started_at: "2026-12-01T09:10:00Z"
  impact_started_at: "2026-12-01T09:12:00Z"
  first_signal_observed_at: "2026-12-01T09:12:10Z"
  alert_fired_at: "2026-12-01T09:14:30Z"
  notification_sent_at: "2026-12-01T09:14:32Z"
  notification_delivered_at: "2026-12-01T09:14:40Z"
  acknowledged_at: "2026-12-01T09:17:10Z"
  incident_confirmed_at: "2026-12-01T09:19:00Z"
  mitigation_started_at: "2026-12-01T09:22:00Z"
  customer_impact_ended_at: "2026-12-01T09:38:00Z"
  incident_resolved_at: "2026-12-01T09:45:00Z"
```

In production systems, never overwrite timeline entries as state changes. Store immutable events or audit history so event ordering can be reconstructed. Each event should carry `event_id`, `incident_id`, `source`, `actor`, `occurred_at`, `recorded_at`, and `correlation_id` when joining across systems.

`occurred_at` is when the event actually happened at the source; `recorded_at` is when the analytics store received or persisted it. Their difference exposes ingest lag. Storing only one timestamp makes it impossible to distinguish late detection from delayed telemetry.

## 6. Normalizing Clocks and Timestamp Quality

Cross-system duration measurements are reliable only when clocks are synchronized. Use UTC and synchronize clocks via an organization-supported mechanism such as NTP. Within a single process, monotonic clocks suit interval measurement because they avoid jumps from clock adjustments; for cross-system events, UTC wall-clock timestamps remain required.

Recommended quality checks:

- Timestamps must not lie in the future beyond an allowed tolerance.
- `acknowledged_at` must not precede `notification_delivered_at` in the same timeline unless late event arrival is explained.
- `impact_started_at` must not follow `customer_impact_ended_at`.
- Events include both `occurred_at` and `recorded_at` to spot ingest delay.
- Clock skew per source is measured or flagged; never silently alter raw source data.
- Duplicate events are deduplicated via stable IDs while retaining retry traces if needed.

If timestamps fall out of order due to clock skew, flag the record as low quality or adjust using a documented rule. Never silently clamp negative durations to zero, as doing so hides clock errors and makes metrics appear artificially better.

## 7. Setting Distinct Targets by Incident Type and Severity

No single TTD/TTA target fits every incident type. Targets must reflect impact severity, SLOs, error budgets, blast-radius velocity, remaining runway before severe consequences, and team response capacity.

| Incident Type | Priority Detection Objective | Priority Acknowledgement Objective | Basis for Target |
|---|---|---|---|
| Availability page | Detect quickly when critical journeys fail | Immediate human ownership per on-call schedule | Availability SLO, journey criticality, blast radius |
| Error-rate/SLO burn | Detect via burn rate and short/long windows | Page proportional to error budget consumption | Error budget, traffic volume, required response window |
| Latency | Detect customer-meaningful p95/p99 breaches | Prioritize by journey and degradation degree | Latency SLO, request type, regional impact |
| Saturation/capacity | Warn early before capacity impacts service; separate warning from impact page | Warnings may ticket; page when impact or imminent risk is high | Time to exhaustion, load growth rate, scaling headroom |
| Dependency/region | Detect root cause and impact by region | Coordinate dependency owner and service owner | Dependency map, failover, affected services/customers |
| Queue/backlog | Detect when age/lag threatens business SLA | Route to team owning consumers or dependency | Deadlines, message age, throughput, drain time |
| Telemetry/alert delivery | Detect loss of observability or paging | Escalate to platform/observability per policy | Freshness SLO, delivery SLO, independent monitoring |

For each combination of `primary_type` and `severity`, define target TTD, notification delay, and TTA. Tiers can vary: warnings open tickets during business hours; pages require acknowledgement per on-call schedule; critical incidents escalate faster. Never pick a target merely because it is a round number; document the rationale and validate it against historical incidents.

## 8. Example Calculating TTD, TTA, and Confirmation Time

Suppose incident `INC-4821` is a checkout availability outage in `region-a`. The timeline shows:

| Milestone | UTC Time |
|---|---|
| Customer impact starts | 09:12:00 |
| First signal observed | 09:12:10 |
| Alert firing | 09:14:30 |
| Notification delivered | 09:14:40 |
| On-call acknowledge | 09:17:10 |
| Incident confirmed | 09:19:00 |
| Mitigation starts | 09:22:00 |
| Customer impact ends | 09:38:00 |
| Incident resolved after verification | 09:45:00 |

From these milestones:

- TTD = 09:14:30 − 09:12:00 = **2 minutes 30 seconds**.
- Alert evaluation delay = 09:14:30 − 09:12:10 = **2 minutes 20 seconds**.
- Notification delivery time = 09:14:40 − 09:14:30 = **10 seconds**.
- TTA = 09:17:10 − 09:14:40 = **2 minutes 30 seconds**.
- Time to confirm = 09:19:00 − 09:17:10 = **1 minute 50 seconds**.
- Time to mitigate = 09:22:00 − 09:12:00 = **10 minutes**.
- Time to restore = 09:38:00 − 09:12:00 = **26 minutes**.
- Time to resolve = 09:45:00 − 09:12:00 = **33 minutes**.

This example shows the alert detected the issue in 2 minutes 30 seconds, while the on-call team took another 2 minutes 30 seconds to acknowledge. If TTD meets target while TTA misses target, prioritize checking on-call schedules, escalation, receiving channels, and acknowledgement workflows. If TTA meets target while time to restore is long, examine runbook quality, operator permissions, dependencies, and mitigation mechanisms.

## 9. Measuring Distributions, Not Just Averages

Incident durations are typically skewed: many outages are detected quickly while a few drag on much longer. Averages get pulled by outliers and obscure the typical experience.

Report by `primary_type`, `severity`, service, region, and time period:

- **P50/median:** typical experience.
- **P90 or P95:** the slow tail, often revealing hard-to-detect or hard-to-acknowledge cases.
- **Target attainment rate:** incidents meeting TTD/TTA targets divided by eligible incidents.
- **Sample count:** number of incidents used; avoid over-interpreting percentiles on tiny samples.
- **Unacknowledged count:** pages that timed out or escalated without an owner must be surfaced separately rather than dropped.

Example review table by incident type:

| Type | Incident Count | TTD P50 | TTD P95 | TTA P50 | TTA P95 | Target Attainment |
|---|---:|---:|---:|---:|---:|---:|
| Availability | 18 | 2.4 min | 8.2 min | 1.8 min | 6.5 min | 94% |
| Error rate | 24 | 3.1 min | 11 min | 2.0 min | 9.0 min | 88% |
| Latency | 12 | 5.5 min | 18 min | 2.6 min | 12 min | 83% |
| Saturation | 9 | 14 min | 42 min | 8 min | 31 min | 78% |

These table figures are illustrative examples, not benchmarks or universal SLAs. When sample sizes are small, display counts and observation windows; avoid declaring a team weak from a single percentile over a handful of incidents.

Never collapse all incident types into a single module-wide MTTA to rank teams. Capacity issues can be spotted earlier via forecasting, whereas sudden availability outages have shorter detection windows. Compare cohorts with matching definitions, severities, and scopes.

## 10. Handling Unacknowledged Incidents and Censored Data

An unacknowledged page has no completed TTA. Never exclude it from calculations, as doing so makes MTTA look artificially better. Record state `unacknowledged`, escalation timestamps, timeouts, and final outcome. In reports, state the unacknowledged percentage and wait time up to the end of the reporting window.

For incidents still open, TTD may be known while time to restore and time to resolve are incomplete. This is right-censored data. Never substitute the current clock time as a completion duration; report open incidents and elapsed duration separately. When reporting completed percentiles, explicitly state that only closed incidents are included and track open incidents alongside them.

If an alert failed delivery because of a provider outage, human TTA never started under a delivery-based definition. Report notification delivery failures and send-to-receipt/timeout intervals separately. Never blame on-call responsiveness for paging delivery outages.

## 11. Avoiding Common Biases

- **Starting the clock at incident creation:** artificially shrinks TTD when incidents are opened late. Use evidence-backed impact onset.
- **Using alert firing instead of impact onset:** hides late-detecting rules. Store both timestamps separately.
- **Treating provider HTTP 2xx as acknowledgement:** provider acceptance does not prove human ownership.
- **Counting every alert as an incident:** one outage can fire multiple alerts across groups or layers; use correlation and incident IDs.
- **Dropping unacknowledged pages:** artificially flatters MTTA; surface timeouts and unacknowledged alerts explicitly.
- **Mixing warnings and pages:** the two channels carry different response expectations; stratify by severity.
- **Failing to split incident types:** a single rollup conceals categories with poor TTD/TTA.
- **Ignoring clock skew and ingest lag:** produces negative durations or scrambled order; preserve source and recorded timestamps.
- **Optimizing speed alone:** fast pages sent to the wrong team, wrong severity, or noisy channels still reflect poor alert quality.

## 12. Building Dashboards and Reports by Incident Type

Review dashboards should filter by `primary_type`, `cause_type`, `severity`, service, region, owner team, detection source, and time range. Every summary chart should link through to the incident list so viewers can inspect samples, timelines, and outliers.

Useful charts include:

- TTD P50/P90/P95 distributions by type and severity.
- TTA distributions and unacknowledged page rates by on-call team.
- Notification delivery delay and delivery failure rate by receiver/provider.
- Time to confirm and time to mitigate by cause type.
- Time to restore and percentage of incidents restored within SLO targets.
- Incident counts by type, region, and detection source.
- Percentage of incidents with `measured` versus `estimated`/`unknown` `impact_started_at`.

When comparing over time, keep definitions, filters, and windows identical. Annotate changes to taxonomies, alert rules, schedules, or providers to explain step changes in the data. If `primary_type` assignment rules change, do not stitch historical series together as though definitions stayed constant.

## 13. Turning Metrics into Improvements

Long TTD can stem from missing SLIs, overly high thresholds, long `for` durations, missing synthetic checks, slow scrapes, or regions lacking telemetry. Long TTA can stem from broken routing, stale schedules, delivery failures to devices, escalations lacking backups, or unclear messages that obscure urgency. Long time to confirm can stem from missing runbooks, unsegmented dashboards, or incidents lacking an incident commander.

During reviews, pick tail-latency TTD/TTA incidents and walk through their timelines. Ask:

1. When did the first signal appear, and could impact have been detected earlier?
2. Is the rule sensitive enough without generating false pages under normal data?
3. Did the alert reach the right receiver with a receipt, and escalate if unacknowledged?
4. Did the page state service, region, severity, SLO, and runbook?
5. Did the responder have the permissions and data to confirm, mitigate, and hand off ownership?
6. When did the service recover per SLI/SLO, and did the alert/incident close at the right time?

Every improvement needs an owner, due date, and re-measurement plan. For instance, if dependency page P95 TTA is long because a receiver routes to an unstaffed team, fix the schedule/route and verify with a test notification. If latency TTD is slow because metrics are global only, add journey/region SLIs and replay fixtures before promoting the new rule to production.

Never try to lower MTTA by telling responders to acknowledge every page before reading or accepting ownership. That improves numbers on paper without improving response. Acknowledgements must remain operationally meaningful; fake or automated acks designed solely to halt escalation must be surfaced and separated from genuine human acceptance.

## 14. End-to-End Testing of Timeline Milestones

Create scenarios with ground truth and expected timestamps for each incident type. Run them in staging or against test receivers to verify milestones from signal to response.

| Scenario | What to Verify | Expected Result |
|---|---|---|
| Sudden availability loss | Impact onset, first signal, firing, and page delivery | TTD and delivery delay meet severity targets |
| Gradual error rate rise | Evaluation window, volume guard, burn rate | Impact onset and firing recorded accurately; no paging on tiny volume |
| Regional latency spike | Regional/journey SLI and routing | Right region detects and right owner receives page |
| Saturation before impact | Early warning/forecast vs. impact SLI | Early capacity alert logged; impact onset not misattributed |
| Dependency fault with cache/failover | Cause onset vs. customer impact onset | Cause logged without false customer-impact incident while mitigated |
| Slow-draining queue | Alert resolved, backlog drain, stable window | Incident stays open until queue/SLA recovers |
| Unacknowledged page | Page timeout and escalation | Marked `unacknowledged`, retained in reports |
| Slow/failing notification provider | Sent, accepted, delivered, or timeout | Delivery delay separated from human TTA |
| Clock skew | Inconsistent `occurred_at` and `recorded_at` | Bad timestamps flagged; no silent negative durations |
| Multi-alert incident | Correlation and deduplication | One incident, multiple events; TTD/TTA not double-counted |

With each test, record rule version, route, fixture, receiver, and execution time. Never send test pages to production on-call schedules. If simulating time, specify wall clock versus simulated clock and ensure the evaluator receives enough samples for `for`, scrape interval, and `group_wait`.

## 15. Measurement Quality Checklist

- [ ] Impact onset is defined per incident type and cause onset is stored separately.
- [ ] Milestones capture alert firing, notification sent/accepted/delivered, acknowledge, and confirm.
- [ ] Acknowledgement signifies human ownership, not merely opening or reading a message.
- [ ] Events include UTC timestamps, source, actor, event ID, and recorded time.
- [ ] Delivery failures are separated from on-call human response time.
- [ ] Incidents are classified by impact, cause, severity, service, and region.
- [ ] Reports show P50/P90/P95, target attainment rate, sample counts, and unacknowledged cases.
- [ ] Open and unacknowledged incidents are neither dropped nor assigned fake completion times.
- [ ] Targets align with SLOs, severity, and team response capacity.
- [ ] Tests cover each incident type, recovery, retries, clock skew, and multi-alert incidents.
- [ ] Dashboards link to timelines and underlying evidence for outlier investigation.
- [ ] Every improvement has an owner, due date, and re-measurement plan.

## 16. Completion Criteria

A TTD and TTA measurement system meets requirements when every incident type has defined impact onset and detection criteria; notification delivery, acknowledgement, and confirmation are recorded separately; timestamps include source and quality metadata; results are analyzed by severity/service/region using percentiles and target attainment; unacknowledged or ongoing incidents are reported transparently; and data drives verified improvements across rules, routing, runbooks, and on-call workflows.

Measuring each interval accurately shows teams exactly where to invest. Faster detection demands better signals and rules; faster acknowledgement demands clear routing, delivery channels, and ownership; faster confirmation demands solid context, dashboards, and runbooks. When these intervals are kept distinct and analyzed by incident type, alert improvement rests on evidence rather than an opaque aggregate average.
