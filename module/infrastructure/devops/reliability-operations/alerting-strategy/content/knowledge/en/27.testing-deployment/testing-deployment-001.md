# Building Test Datasets for Normal, Fault, and Recovery States

An alert rule can be syntactically valid and still fail in operations: a threshold may be too sensitive to normal fluctuations, detect faults too late, continue paging after the service has recovered, or miss impact in a region. Testing with a few ad-hoc values is not enough to catch these issues. You need a dataset representing normal states, failure modes, and recovery processes, accompanied by expected labels to validate the entire alerting pipeline.

In `DEVOPS_ALERTING_STRATEGY`, alerts must be based on service health signals, SLOs, and user impact. Therefore, a test dataset must represent both technical metrics and service impact, incident start/end times, affected regions, alert states, and expected actions. A good dataset helps answer: does the rule detect issues on time, does it fire falsely under normal conditions, does it route to the right team, and does it stop paging once the signal has recovered?

After this lesson, learners will be able to:

- Design a unified schema for metric samples, alert events, and incident ground truth.
- Generate reproducible datasets for normal, fault, recovery, and edge-case scenarios.
- Simulate multiple failure modes covering availability, latency, error rate, saturation, telemetry, and dependencies.
- Test grouping, deduplication, inhibition, routing, and the firing/resolved lifecycle.
- Evaluate false positives, false negatives, detection delay, recovery delay, and routing accuracy.
- Manage fixtures safely without real customer data or real secrets.

## 1. Defining Testing Objectives and Scope

Before generating data, define what the dataset will test. Do not start by generating millions of metric rows and figuring out how to use them afterward. Each scenario must map to an operational question and an expected outcome.

| Objective | Test Question | Expected Observation |
|---|---|---|
| Detect abnormal state | When an SLI breaches a threshold or SLO burns rapidly, does the alert fire? | Correct alert, severity, owner, and timing |
| Avoid false positives | When traffic increases legitimately or metrics fluctuate normally, does the alert stay in a normal state? | No out-of-policy pages |
| Detect accurate scope | If a fault occurs in only one region or service, do labels preserve the correct scope? | No incorrect cross-region/service merging |
| Reduce noise | Are multiple events from the same root cause grouped or deduplicated properly? | One appropriate notification while retaining all member events |
| Safe inhibition | Are symptom alerts inhibited within the right scope while impact alerts are still sent? | Correct targets suppressed; actionable signals still reach the owner |
| Recovery | When metrics return to normal, does the alert resolve and is the incident verified? | No prolonged paging; correct state transitions |
| Delivery pipeline | Do webhooks, receivers, and incident integrations handle retries/errors? | No lost events, no duplicate records created |

Testing scope should be recorded alongside the rule version, Alertmanager configuration, dashboards, service catalog, and dataset version. If a rule changes, you need to know which results belong to which version to make meaningful comparisons.

## 2. Building a Unified Test Data Schema

A dataset typically has three layers: time-series metrics, events emitted by the system, and ground truth labels defined by the scenario author. Do not merge these three layers into a single `expected_alert` column, as doing so makes it hard to distinguish input data from the output the system is supposed to produce.

### 2.1. Metric Sample

Each sample should contain at least the following fields:

| Field | Meaning |
|---|---|
| `timestamp` | Observation time in UTC, ISO 8601; precision must be consistent across samples |
| `service` | Measured service |
| `environment` | Environment, e.g., `staging` or `production-sim` |
| `region` | Region originating or serving the request |
| `metric` | Standard metric name |
| `value` | Numeric value of the sample |
| `unit` | Unit such as `requests/s`, `seconds`, `percent`, `count` |
| `scenario_id` | Scenario that generated the sample to trace back to the data source |
| `phase` | `normal`, `fault`, `recovery`, or `edge` |

Keep labels stable with reasonable cardinality. Do not use `request_id`, email, user ID, or timestamp as labels. If per-request details are needed for illustration, use synthetic data in a separate log fixture and do not include them in alert grouping keys.

### 2.2. Alert Event

Input or expected events should have clear identifiers and states:

| Field | Meaning |
|---|---|
| `event_id` | Unique ID, stable across retries of the same event |
| `alert_fingerprint` | Alert identifier based on its label set |
| `alertname` | Rule name |
| `status` | `firing` or `resolved` |
| `severity` | Level such as `warning` or `page` |
| `service`, `environment`, `region`, `owner_team` | Routing context |
| `starts_at`, `ends_at` | Alert start and end times, if available |
| `group_key` | Notification grouping key if used by the system |
| `incident_id` | Linked incident ID, if an incident was created or matched |

### 2.3. Scenario Ground Truth

Ground truth describes what actually happens in the simulated data, independent of rule output:

- `scenario_id`, description, and severity level.
- `fault_start`, `fault_end`, `recovery_start`, if the scenario has phased recovery.
- `affected_services`, `regions`, `journeys`, or related dependencies.
- `expected_alerts`, `forbidden_alerts`, and `expected_routes`.
- `expected_incident` or the reason why creating an incident is unnecessary.
- `expected_suppression`, including targets allowed to be suppressed and targets that must continue firing/sending.
- `expected_recovery_window`, the observation window required before confirming stability.

Ground truth labels must not be generated from the output of the rule under test. If you take the rule's output as the correct label, the test suite will merely confirm existing behavior and fail to detect false negatives.

## 3. Partitioning Data by State

A minimal dataset must include normal, fault, and recovery states. In practice, edge-case data, missing data, and combined interaction scenarios should also be added.

| Group | Content | Purpose |
|---|---|---|
| Normal (`normal`) | Legitimate low/high load, fluctuations, peak hours, batch jobs, normal deployments | Verify alerts do not fire unintentionally |
| Fault (`fault`) | Increased error rate, high latency, saturation, dependency failure, region disconnect | Verify detection, severity, and routing |
| Recovery (`recovery`) | Metrics gradually decrease, service returns to healthy, backlog drains, failover completes | Verify resolution, recovery time, and prevention of prolonged paging |
| Edge (`edge`) | Very low volume, brief spikes, zero values, missing samples, counter resets | Verify guards and behavior with imperfect data |
| Combined (`combined`) | Deployment concurrent with high load, dependency fault with failover, two independent faults | Verify grouping, correlation, and inhibition |

Do not partition datasets solely by sample count. One million normal samples and one fault sample do not make a useful test for a critical alert. Balance by scenario and by the type of decision being verified. For rare but severe incidents, proactively create controlled fixtures to cover trigger conditions.

## 4. Generating Sufficiently Diverse Normal Series

Normal data must reflect realistic variation. If you only generate a flat, stable line, almost every rule will look fine in tests but fire falsely on real traffic.

Patterns to include:

- Low, medium, and high load still within capacity.
- Hourly or day-of-week cycles.
- Short spikes due to batch jobs, cache warm-up, or legitimate traffic bursts.
- Traffic shifts between regions due to normal routing.
- Successful deployments with brief restarts that do not breach SLOs.
- Low error rates within the error budget.
- Metrics oscillating around a threshold without breaching it for long enough.
- Low volume causing percentages to fluctuate, though sample counts are insufficient to page.

Example of normal request rate and error ratio over time:

| UTC Time | Request rate (req/s) | Error ratio | Phase | Expectation |
|---|---:|---:|---|---|
| 09:00 | 120 | 0.10% | normal | Do not page |
| 09:05 | 145 | 0.12% | normal | Do not page |
| 09:10 | 310 | 0.18% | normal-burst | Do not page if burst is within limits |
| 09:15 | 170 | 0.11% | normal | Do not page |
| 09:20 | 90 | 0.20% | normal-low-volume | Apply volume guard |

Do not use this small table to define production thresholds. It only illustrates structure and expectations. Actual fixtures need enough samples to cover `rate()` windows, `for` durations, scrape intervals, and notification wait times.

## 5. Generating Fault Data by Impact Pattern

Do not create only a "high CPU" scenario. Alerts must reflect multiple failure modes because each type has different signals, latencies, and actions.

| Failure Mode | Data to Generate | Expected Alert |
|---|---|---|
| Reduced availability | Failed requests, failing health checks, incomplete synthetic journeys | Availability/SLO burn or endpoint unavailable |
| Increased error rate | Rising 5xx counters, error ratio per region/service exceeding target | High error ratio, SLO burn |
| Increased latency | Histogram buckets or quantiles increasing over the window | Latency/SLO alert |
| Saturation | CPU, memory, connection pool, queue, or disk approaching limits | Capacity/saturation warning or impact-based page |
| Dependency failure | Timeouts, connection refused, DNS failure, replication lag | Dependency alert and corresponding impact alert |
| Region impairment | One region loses network or receives failing traffic; others remain healthy | Region-accurate alert; no cross-region grouping or inhibition |
| Data/telemetry loss | Missing metric samples, scrape errors, stale timestamps | Pipeline/observability alert; do not conclude service is healthy |
| Stuck workload | Queue not draining, worker heartbeats stopped, jobs past deadline | Stuck/lag alert per policy |

Each scenario should specify the start condition, rate of increase/decrease, duration, affected region, related metrics, and actionable steps. Include both sudden spikes and gradual degradations; a rule may detect one well while missing the other.

## 6. Simulating the Recovery Process, Not Just Returning to Healthy

Recovery is not a single point where a metric touches the normal threshold. A service might stop producing new errors yet still have a backlog, retry storm, high latency, or unreturned capacity. Datasets need to model recovery across phases:

1. **Mitigation starts:** traffic is rerouted, a rollback is executed, or a dependency is restored.
2. **Primary symptoms drop:** error rate and latency begin trending downward.
3. **Backlog drains:** queue depth and message age decrease; workers catch up with load.
4. **Stabilization:** SLIs/SLOs stay within limits throughout the verification window.
5. **Completion:** alerts resolve, the incident is closed per criteria, and follow-up tasks are recorded.

For example, after a database is restored, API error ratios may drop immediately while queues remain elevated for 20 minutes. If a queue backlog alert resolves too early or an incident closes as soon as the database is healthy, the on-call team may miss the remaining impact. Generate data where primary metrics recover first and secondary metrics recover later to test resolution logic and incident closure conditions.

| UTC Time | Error ratio | Queue depth | Database health | Phase | Expectation |
|---|---:|---:|---|---|---|
| 10:00 | 12% | 8,000 | unhealthy | fault | Page impact and dependency |
| 10:05 | 7% | 9,500 | recovering | mitigation | Incident remains open |
| 10:10 | 0.8% | 7,000 | healthy | recovery | Error alert may resolve per rule; monitor backlog |
| 10:20 | 0.2% | 2,000 | healthy | recovery | Do not close if queue still breaches threshold |
| 10:30 | 0.1% | 100 | healthy | stable | Start/confirm stability window |

The times and thresholds in this example are hypothetical. In real datasets, choose recovery windows based on SLOs, queue characteristics, processing time, and business requirements.

## 7. Creating Reproducible Fixtures with JSONL and YAML

Small fixtures can be stored in JSON Lines (one event per line) or YAML. JSONL is convenient for sequential replay; YAML is convenient for describing scenarios and expectations. Keep input data separate from expected output so tests can catch broken rules.

Example of a YAML scenario:

```yaml
scenario_id: checkout-region-a-error-spike
description: Error rate increases in one region then recovers after rollback
service: checkout
environment: staging
region: region-a
timeline:
  start: "2026-12-01T09:00:00Z"
  fault_start: "2026-12-01T09:10:00Z"
  mitigation_start: "2026-12-01T09:20:00Z"
  recovery_start: "2026-12-01T09:25:00Z"
  stable_at: "2026-12-01T09:40:00Z"
expected:
  alerts:
    - name: CheckoutHighHttp5xxRatio
      first_firing_by: "2026-12-01T09:17:00Z"
      severity: page
      owner_team: team-checkout
    - name: CheckoutHighHttp5xxRatio
      status: resolved
      after: "2026-12-01T09:25:00Z"
  forbidden_alerts:
    - UnrelatedRegionUnavailable
  incident:
    required: true
    close_after_stable: true
    stable_window_minutes: 10
```

Example of JSONL events (each object is an independent line):

```jsonl
{"timestamp":"2026-12-01T09:00:00Z","scenario_id":"checkout-region-a-error-spike","service":"checkout","environment":"staging","region":"region-a","metric":"http_error_ratio","value":0.001,"unit":"ratio","phase":"normal"}
{"timestamp":"2026-12-01T09:10:00Z","scenario_id":"checkout-region-a-error-spike","service":"checkout","environment":"staging","region":"region-a","metric":"http_error_ratio","value":0.12,"unit":"ratio","phase":"fault"}
{"timestamp":"2026-12-01T09:20:00Z","scenario_id":"checkout-region-a-error-spike","service":"checkout","environment":"staging","region":"region-a","metric":"http_error_ratio","value":0.07,"unit":"ratio","phase":"mitigation"}
{"timestamp":"2026-12-01T09:30:00Z","scenario_id":"checkout-region-a-error-spike","service":"checkout","environment":"staging","region":"region-a","metric":"http_error_ratio","value":0.002,"unit":"ratio","phase":"recovery"}
```

The timestamps, service names, and values above are for testing only. Do not mix staging fixtures with production metrics or send them to live on-call receivers.

## 8. Covering Grouping, Deduplication, and Inhibition

An alerting test dataset must include scenarios where multiple alerts occur simultaneously. Testing rules in isolation cannot show how the system handles noise when one incident produces multiple symptoms.

| Scenario | Input Data | Expected Result |
|---|---|---|
| Webhook retry | Same `event_id` sent multiple times | Only one logical event and no duplicate incident/page created |
| Multiple pods failing the same dependency | Multiple fingerprints sharing service, region, dependency | Group notification; retain individual fingerprints inside the incident |
| Cause and symptom | Dependency unavailable alert together with probe failures | Inhibition suppresses only symptom targets in the matching scope |
| Impact concurrent with cause | SLO burn and dependency alert firing together | Impact alert is still sent to the service owner |
| Two different regions | Region A failing, region B healthy or having an independent fault | No cross-region suppression or grouping |
| Source resolved, target still firing | Root cause recovered while symptom persists | Target is re-notified per policy and continues to be monitored |
| Silence expires | Alert still firing after maintenance window | Notifications return to normal routing |

Fixtures should include both `expected_suppressed` and `expected_not_suppressed`. Do not merely assert that notification count decreased. Verify that suppressed events are still stored, impact alerts are still sent, and suppression reasons are traceable.

## 9. Designing a Deliberate Scenario Matrix

A matrix helps identify coverage gaps before running tests. You can start with the following dimensions:

| Data Dimension | Values to Include |
|---|---|
| Phase | normal, fault, mitigation, recovery, stable |
| Severity | info, warning, page |
| Region | single-region, multi-region, failover region |
| Traffic | low, normal, high, legitimate burst |
| Failure mode | spike, sustained, gradual, intermittent, dependency, telemetry loss |
| Data quality | complete, missing, stale, reset, out-of-order |
| Alert interaction | independent, duplicate, grouped, inhibited, silenced |
| Delivery | success, retry, timeout, receiver unavailable |
| Recovery | fast, slow, incomplete, recurring |

You do not need the Cartesian product of all values, as the number of combinations grows rapidly. Use risk analysis to select critical combinations, add pairwise coverage for interacting dimensions, and keep dedicated scenarios for high-consequence failures such as losing a region, rapid SLO burn, or telemetry pipeline data loss.

Each scenario should have a stable ID, short description, test objective, seed if randomly generated, simulation duration, rule/config version, and expected outcome. For randomly synthesized data, fix the seed so results are reproducible.

## 10. Attaching Ground Truth and Scoring Results

To evaluate alerts, match actual output against ground truth by alert name, service, region, time interval, and severity. Do not match solely on alert name; the same alert may fire in two regions or multiple times in one scenario.

Basic concepts:

- **True positive (TP):** an alert is fired when ground truth confirms an alertable condition.
- **False positive (FP):** an alert fires in a normal situation or one that does not require action per policy.
- **False negative (FN):** an alertable condition occurs, yet the system fails to fire the appropriate alert within the required deadline.
- **True negative (TN):** a non-alertable situation where the system does not fire the corresponding alert.

Computable metrics:

\[
Precision = \frac{TP}{TP+FP}, \qquad Recall = \frac{TP}{TP+FN}
\]

High precision indicates that most fired alerts are justified; high recall indicates that few alertable situations are missed. For paging alerts, do not optimize precision by sacrificing recall on severe incidents. Analyze separately by severity and scenario type.

In addition to precision/recall, measure:

- **Detection delay:** `first_firing_at - fault_start`.
- **Notification delay:** `notification_delivered_at - first_firing_at`.
- **Recovery delay:** `resolved_at - recovery_start` or relative to the stable milestone as defined by the test.
- **Duplicate notification rate:** number of repeated notifications for the same action/incident.
- **Routing accuracy:** proportion of alerts reaching the correct owner/receiver.
- **Suppression error:** number of alerts that should have been sent but were hidden by inhibition/silence/grouping.

Clearly define how an alert is matched to an incident, time tolerances, and how repeated alerts are handled. Otherwise, the same incident may be counted as multiple TPs or FPs depending on counting rules.

## 11. Verifying Firing, Resolved, and Incident States

Alert rules, notifications, and incidents have different lifecycles. Datasets must test each layer:

1. When the metric condition breaches the threshold and persists long enough, the alert transitions to `firing`.
2. The alert is sent to the right receiver according to severity, owner, environment, and region.
3. Retried events do not create additional duplicate logical alerts/incidents.
4. When the metric returns to normal, the alert transitions to `resolved` per the rule and state-retention policy.
5. An incident is closed only when SLI/SLO impact recovers across the verification window, not solely because a single alert resolved.
6. Follow-up tasks may remain open after the incident closes and must retain their own owner.

Add tests for rapid state transitions: firing then resolving before `group_wait` elapses, re-firing after a short gap, or a source alert resolving while the target is still firing. These cases help catch delayed, duplicate, or dropped notifications during state changes.

## 12. Creating Missing Data and Faulty Telemetry Scenarios

An alerting system must not treat missing data as healthy. Create fixtures for:

- Metrics missing for one or more scrape intervals.
- Timestamps older than the freshness threshold.
- Counter resets after restarts.
- Late or out-of-order samples.
- Missing or renamed labels.
- Histograms missing buckets or total series.
- Collector/exporter down while the service continues serving requests.

Expected results may be a dedicated telemetry alert or an "insufficient data" state on dashboards. Never infer `resolved` simply because a query stops returning series. Define semantics for each metric and alert evaluation system—for example, using `absent()`/`absent_over_time()` where appropriate—along with clear scope labels.

Test both the case where a metric equals 0 and the case where the metric does not exist. These two states differ: zero can be a valid measurement; missing may indicate an instrumentation or pipeline failure.

## 13. Safe and Reproducible Test Execution Workflow

A practical workflow can include:

1. Select the scenario ID and fixture version; confirm the data belongs exclusively to a test environment.
2. Validate schema, timestamps, units, required labels, and ground truth.
3. Start the rule evaluator/Alertmanager in an isolated environment or test route.
4. Replay samples at an appropriate time rate; if accelerating time, preserve window and `for` semantics.
5. Collect alert outputs, notifications, incidents, and integration logs into the test pipeline results directory.
6. Match outputs against ground truth, compute metrics, and check expected/forbidden alerts.
7. Save rule/config versions, fixture hash, seed, and execution timestamp for reproducibility.
8. Clean up test data per retention policy and confirm test receivers stop sending notifications.

Do not replay fixtures into production receivers or live on-call schedules. If external integrations must be tested, use a sandbox receiver, dedicated test labels, and verify routes cannot match production pages. Avoid real emails, phone numbers, tokens, webhook URLs, or personal data in fixtures.

When simulating time, pay attention to `group_wait`, `group_interval`, `repeat_interval`, `for`, and scrape intervals. Fast-forwarding excessively can prevent the evaluator from receiving enough samples or properly simulating hold durations. Document whether tests run on wall clock or simulated clock.

## 14. End-to-End Testing Across Required Groups

| Test Group | Minimum Scenarios | Pass Criteria |
|---|---|---|
| Normal | Steady load, legitimate bursts, deployments not affecting SLOs | No out-of-policy pages |
| Fault | Error ratio, latency, saturation, or dependency breaching thresholds | Correct alert name, severity, owner, and detection deadline |
| Recovery | Metrics decrease, backlog drains, SLI stabilizes | Alert resolves on time; incident closes after verification window |
| Multi-region | One region impaired, other healthy or receiving failover traffic | Accurate region; no cross-region grouping/suppression |
| Multi-alert | Duplicate, group, inhibition | Reduces repeated pages while preserving events and impact alerts |
| Telemetry | Missing/stale/reset/out-of-order | Detects data faults; does not treat missing data as healthy |
| Delivery | Retry, timeout, receiver/API unavailable | No lost events, no duplicate incidents, integration errors observable |
| Edge | Low volume, short spikes, oscillating threshold | Volume guard and `for` operate as designed |

## 15. Example of a Complete Three-Phase Fixture

Scenario `api-latency-recovery-01` simulates an API with a normal baseline, sustained latency increase, and recovery after a rollback. The fixture needs enough samples before, during, and after the fault for the evaluator to process time windows.

| Phase | Latency p95 (ms) | Error ratio | Request rate (req/s) | Expected alert |
|---|---:|---:|---:|---|
| Normal | 180 | 0.2% | 220 | Do not page |
| Normal burst | 260 | 0.3% | 520 | Do not page if still within SLO |
| Fault start | 850 | 2.0% | 230 | Warning if condition persists |
| Fault sustained | 1,600 | 9.0% | 210 | Page per SLO/latency rule |
| Mitigation | 900 | 3.0% | 215 | Incident remains open |
| Recovery | 320 | 0.5% | 225 | Alert may resolve per rule; verify stability |
| Stable | 190 | 0.2% | 220 | Do not page; incident eligible for closure |

Scenario expected outcomes should also define `first_firing_deadline`, owner, runbook, incident requirement, recovery window, and alerts forbidden from firing. Do not store only metric values; store exact timelines to compute detection delay and recovery delay.

## 16. Maintaining Dataset Quality

Test datasets become stale as services change metrics, SLOs, topology, or routing policies. On each update:

- Version schemas and scenarios; never silently change the meaning of an old field.
- Review ground truth with service and SLO owners.
- Add fixtures for anonymized or safely reconstructed real incidents.
- Remove samples with wrong units, inconsistent timestamps, or invalid labels.
- Keep seeds and hashes to reproduce synthetic data.
- Verify there are no secrets, PII, or sensitive production payloads.
- Run the regression suite before merging rule or Alertmanager config changes.

When converting a real incident into a fixture, keep only the characteristics needed for testing. Replace customer names, IDs, internal URLs, and sensitive data with synthetic values; reduce granularity if attribute combinations could identify individuals or organizations.

## 17. Pre-Acceptance Checklist for a Dataset

- [ ] Includes normal, fault, mitigation, recovery, and stable scenarios.
- [ ] Contains enough samples for every metric window, `for` duration, and grouping duration under test.
- [ ] Has ground truth independent of rule outputs.
- [ ] Uses consistent service, environment, region, timestamp, unit, and scenario ID fields.
- [ ] Has positive and negative cases for every critical alert.
- [ ] Includes duplicate, grouping, inhibition, retry, and routing cases.
- [ ] Includes missing/stale telemetry, counter resets, and low volume.
- [ ] Defines expectations for firing, resolved, incident, and recovery window.
- [ ] Defines how to compute precision, recall, detection delay, recovery delay, and routing accuracy.
- [ ] Replays in an isolated environment without sending production pages.
- [ ] Fixtures are versioned, reproducible, and free of sensitive data.

## 18. Completion Criteria

A test dataset is ready for use when it represents critical service states, has clear ground truth, is reproducible, and validates both signals that should fire and signals that must not appear. The dataset must demonstrate that rules detect incidents within deadlines, avoid paging under normal conditions, preserve region scope, handle grouping/inhibition safely, and verify recovery based on SLIs/SLOs.

When normal, fault, and recovery states all have data and expected outcomes, operations teams can validate alert changes as part of the deployment workflow. Consequently, every threshold or routing edit has evidence of better detection without adding noise or hiding incidents.
