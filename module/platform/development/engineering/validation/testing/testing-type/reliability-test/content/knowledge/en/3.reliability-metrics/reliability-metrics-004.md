# Error Rate, Incident Frequency, and Downtime

A system can have a low request error rate yet still suffer severe incidents, or experience many minor errors while total downtime remains very short. The three perspectives—**error rate**, **incident frequency**, and **downtime**—describe different dimensions of reliability. Collapsing them into a single number risks overlooking impact severity, recovery time, or a rising trend of incidents.

Within the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, these metrics help define SLIs/SLOs, assess the impact of dependency faults and overload, monitor soak test outcomes, validate failover, and verify recovery against RTO/RPO. This lesson explains how to define, compute, and apply each metric in reliability test scenarios.

## 1. Three Different Measurement Questions

The three metric groups answer three distinct questions:

- **Error rate:** Out of the operations or requests in measurement scope, how many failed to meet the contract?
- **Incident frequency:** Over a given period, how many operational events required investigation or mitigation?
- **Downtime:** How long were users or a user group unable to use the service?

They are related, yet cannot substitute for one another. One incident can cause thousands of requests to fail; another might only slow a handful of requests. A service can emit scattered errors without triggering a major incident. Conversely, one region might lose service completely for a brief period even though the overall monthly error rate stays low.

| Metric | Common Units | Tells You | Does Not Tell You Alone |
|---|---|---|---|
| Error rate | %, errors/request, errors/transaction | Proportion of operations failing the contract | When the issue started, how long it lasted, or how many incidents occurred |
| Incident frequency | Incidents/day, week, month | How frequently incidents appear | How many users each incident affected or how long it lasted |
| Downtime | Seconds, minutes, hours, or % of time | Total time the service failed criteria | Incident count or affected requests if traffic data is missing |

To evaluate properly, read these metrics together with the same scope, time window, and success definition. Do not compare a request-based error rate against minute-based downtime without confirming they share the same journey, tenant, region, and service criteria.

## 2. Defining and Calculating Error Rate

Error rate is typically computed as:

\[
\text{Error rate} = \frac{\text{Failed operations}}{\text{Total valid operations measured}} \times 100\%
\]

The key is defining **failed operations** and **total valid operations**. For an API, a request can count as failed when it times out, returns a contractual error code, or completes with wrong business results. For a payment flow, HTTP 200 is insufficient for success if the order and transaction records mismatch. For asynchronous tasks, define when work counts as completed and how expired or dead-lettered jobs are counted.

Example: in a 10-minute window, a system receives 20,000 valid requests; 120 time out, 40 return server errors, and 20 return verified wrong results. If these groups do not overlap, total failed operations equal 180 and the error rate is 0.9%. If server errors and wrong results can overlap, deduplicate by request ID before computing; never blindly sum separate counters.

Definitional decisions that must be documented clearly:

- **Denominator:** valid requests, started transactions, accepted events, or due jobs? Do requests rejected for invalid user input belong in the service SLI?
- **Response codes:** 4xx codes from invalid input usually differ from 5xx service errors; however, follow the actual contract rather than blindly excluding every 4xx.
- **Timeouts and cancellations:** requests exceeding the deadline are failed outcomes for the committed journey, even when the server logs no exception.
- **Retries:** separate first-attempt failures from final journey outcomes. Successful retries can raise latency and load even though the transaction ultimately finishes.
- **Partial success:** a response with partial data might succeed for one feature and fail for another. Define according to the user contract.
- **Wrong data:** business-incorrect results must count as failures even if the protocol returned success.

Track both absolute counts and percentages. A 10% error rate across 10 requests is just one error, whereas 0.1% across 10 million requests is still 10,000 errors. Ratios compare across load levels; absolute counts reveal impact scale.

## 3. Incident Frequency and How to Count Incidents

Incident frequency is the number of confirmed incidents within a specified period. Before counting, the team must agree on what constitutes one incident. If one lost dependency causes five services to fire alerts simultaneously, that may be one root incident with multiple symptoms rather than five independent incidents. If the same root cause recurs after recovery and incident closure, the organization may record a new incident per incident management rules.

A counting rule should specify:

1. **Incident opening criteria:** SLO breach, critical journey unavailability, wrong data, or an event requiring operational intervention.
2. **Grouping rules:** are alerts sharing the same root cause, scope, and time window merged into one incident?
3. **Closure criteria:** which criteria must the service return to, has data been reconciled, and who confirms closure?
4. **Recurrence rules:** does a relapse after a stability period count as a new incident or a continuation of the previous one?
5. **Severity levels:** classify by scope, duration, journey, and data impact so all incidents are not treated equally.

Frequency can be expressed as incidents per week/month or incidents per unit of operational exposure time. When comparing systems of different scales, consider normalizing by service count, node count, traffic, or risk exposure time. Chosen normalization denominators must be meaningful and kept consistent across periods.

High incident frequency can signal unstable changes, weak configurations, or poor fault isolation. However, rising incident counts can also reflect better detectors and more thorough logging. Therefore, interpret frequency alongside severity, error rate, downtime, and detection quality.

## 4. Downtime and Availability

Downtime is the duration during which a service fails to meet defined usability criteria. Those criteria must tie to user journeys, scope, and quality levels. An API still responding yet breaching p99 severely or returning wrong business results can be classified as degraded or unavailable per the agreed SLI.

Over a measurement window with total committed service duration (T) and total downtime (D), time-based availability can be computed as:

\[
\text{Availability} = \frac{T-D}{T} \times 100\%
\]

For example, in a hypothetical 30-day month, total time is 43,200 minutes. With 30 minutes of downtime, time-based availability is about 99.9306%. State clearly that a 30-day month is a calculation assumption; real windows can be calendar months of 28/29/30/31 days or a rolling window.

Time-based availability differs from request success rate. If a region goes down for 10 minutes during very low traffic, time-based downtime is still 10 minutes while failed requests may be few. If one endpoint suffers a high error rate during peak hours while others stay healthy, aggregate time-based availability may mask the impact on that journey.

For multi-tenant or multi-region services, calculate downtime per scope before aggregating. An outage affecting only one tenant does not necessarily render the entire service unavailable. You can also report **user-minutes impacted** or affected transactions to reflect user scale, provided the formula is documented and avoids double-counting users across intervals.

### Distinguishing Total Outage from Degradation

- **Total outage:** the journey or service is unusable across the defined scope.
- **Partial outage:** only certain endpoints, tenants, regions, or transaction types are unusable.
- **Degraded service:** the service still operates, but latency, data freshness, or quality falls below target.
- **Planned maintenance:** scheduled maintenance duration. Whether it is excluded from SLOs must be defined upfront in the measurement agreement; never exclude it retroactively just to improve reports.

For degraded service, define request- or journey-level SLIs to measure affected operations instead of treating the entire period as complete downtime. Avoid counting an entire minute as completely down if only 5% of requests failed, unless the service agreement specifies a time-based threshold.

## 5. Relationship Between Incident Frequency, MTBF, MTTR, and Availability

Two operational metrics are commonly used to analyze frequency and recovery time:

- **MTBF (Mean Time Between Failures):** average operating time between failures for a repairable system that continues operating. Clearly state when a failure starts counting and which operating duration forms the denominator.
- **MTTR (Mean Time To Repair/Restore/Recover):** average time to repair or restore. The acronym MTTR has several expansions; reports must state whether measurement starts at failure start, detection, or incident creation, and ends at repair completion or when the service returns to user criteria.

In a simplified model with steady operation and repair cycles, approximate availability can be estimated as:

\[
\text{Availability} \approx \frac{\text{MTBF}}{\text{MTBF}+\text{MTTR}}
\]

This formula assumes consistent definitions of MTBF and MTTR, appropriate failure/repair cycles, and relatively stationary event behavior. Do not use it to replace actual SLI-based availability measurements when partial outages, multiple regions, quality degradation, or overlapping failures occur.

For example, if MTBF is 500 hours and MTTR is 2 hours, estimated availability is \(500/(500+2) \approx 99.60\%\). If MTBF stays unchanged while MTTR drops to 1 hour, estimated availability rises to about 99.80%. This shows availability improves by reducing both failure frequency and recovery duration.

To analyze an incident, separate its timestamps:

| Milestone | Meaning |
|---|---|
| Failure start | Impact begins per data or user journey |
| Detection | Detector or operator notices the issue |
| Acknowledgement | Responder confirms and begins handling |
| Mitigation | Impact is reduced or isolated, e.g., traffic shifted to another region |
| Service restore | Journeys and SLIs return to acceptance criteria |
| Data recovery/verification | Data is reconciled, queues drained, and invariants verified |

The interval from failure start to detection is detection latency; detection to mitigation reflects response speed; failure start to service restore is outage duration under the chosen definition. Data recovery can continue after the service resumes serving, so record it separately.

## 6. Connection to SLI, SLO, and Error Budgets

An SLI (Service Level Indicator) measures service quality; an SLO (Service Level Objective) sets a target for an SLI over a time window. The three metric groups in this lesson can support different SLIs:

| SLI | Measurement Method | Example Target to Agree Upon |
|---|---|---|
| Request/transaction success | Valid operations completed accurately / total valid operations | Minimum ratio within measurement window |
| Incident frequency | Incidents per defined severity and scope | Limit on severe incidents per period |
| Time-based availability | Time meeting criteria / total committed time | Minimum monthly or rolling-window availability |
| Recovery duration | Time from failure start to service restore | Recovery target for a specific journey |

Not every organization uses incident frequency as a formal SLI/SLO. Many services use request-based availability or latency as SLIs while treating incident frequency as an operational metric for trend analysis. What matters is clarity of definition and purpose.

An **error budget** is the allowable SLO deviation within a measurement window. If an availability SLO is 99.9% over a 30-day month, the corresponding downtime budget is about 43.2 minutes by time measurement. If 35 minutes have been consumed, roughly 8.2 minutes remain. For request-based SLOs, the error budget is computed from the failed request ratio rather than directly converted into downtime minutes.

When the error budget is exhausted or burning rapidly, the team can restrict risky changes, increase testing, prioritize fixing recurring root causes, and review recoverability. Do not treat the error budget as a quota to intentionally burn; it is a risk management boundary.

## 7. Designing Reliability Tests to Measure All Three Metric Groups

A test needs a baseline, fault conditions, measurement definitions, and pass/fail criteria. Reference sequence:

1. **Choose journey and scope:** identify endpoints or transactions, tenant/region, operating hours, valid request types, and corresponding SLOs.
2. **Lock definitions:** specify which requests count as errors, what counts as an incident, when downtime starts/ends, and how partial outages are counted.
3. **Record baseline:** collect error rate, incident history in the reference period, availability, latency, traffic, queues, and data state.
4. **Inject controlled faults:** slow or sever a dependency, stop an instance, generate overload beyond capacity, induce replica lag, or cause network faults within test scope.
5. **Measure response:** record initial errors, final errors after retries, when the incident is detected, isolation time, failover time, and time for the service to return to criteria.
6. **Verify data:** reconcile ACKed operations, received events, transactions, and post-recovery state; verify RPO.
7. **Evaluate holistically:** compare error rate, incident count, downtime, and recovery duration against SLOs, RTO/RPO, and business criteria.

For example, when stopping one node in a cluster:

- Request error rate shows how many operations failed while shifting traffic.
- Incident frequency records this as one incident in the test window under the agreed counting rule.
- Downtime measures how long the journey failed its SLI, from impact start until returning to threshold.
- RTO assesses service recovery time against target; RPO assesses allowable data loss and the recovery data point.
- Data reconciliation verifies no loss of confirmed writes, no duplicate transactions, and replica convergence.

A scenario can be documented as follows:

```yaml
reliability_measurement:
  journey: checkout
  scope:
    region: test-region
    tenant: test-tenant
  definitions:
    failed_operation: timeout_or_invalid_business_result
    incident_rule: one_root_cause_within_one_impact_window
    downtime_start: first_user_visible_sli_breach
    downtime_end: sustained_sli_recovery
  injected_fault:
    component: payment-dependency
    condition: controlled_unavailability
  measurements:
    - request_error_rate
    - incident_count
    - user_visible_downtime
    - detection_latency
    - mitigation_time
    - service_restore_time
    - data_reconciliation_result
  recovery_targets:
    rto: approved_target
    rpo: approved_target
```

Values such as stability windows, SLI thresholds, RTO, and RPO must be approved by the service owner. Do not treat documentation examples as defaults for production systems.

## 8. Calculation Example: Same Downtime, Different Incident Patterns

Suppose two services both have 40 minutes of total downtime in a month:

- **Service A:** experienced 4 incidents, each lasting 10 minutes.
- **Service B:** experienced 1 incident lasting 40 minutes.

Looking solely at time-based availability in a 30-day month, both have 40 minutes of downtime and roughly 99.9074% availability. Yet their frequency and risk profiles differ. Service A may have a recurring bug causing brief, repeated disruptions; Service B may have one prolonged severe outage. Remediation differs too: A needs root-cause elimination for recurrences and faster detection/mitigation; B needs redundancy, blast-radius containment, and recovery capacity review.

Error rates can also differ if the incidents occurred at different traffic levels. If one 10-minute incident hits during peak hours, failed requests can exceed those of a 40-minute incident during low traffic. Therefore, preserve downtime minutes, incident count, failed operation count, and affected users/transactions together.

## 9. Distinguishing Downtime from RTO and RPO

Downtime measures the duration a service fails defined criteria. RTO is the recovery time objective; RPO is the acceptable data loss limit. These three concepts are related, not synonymous.

- A service may resume serving after 8 minutes (observed downtime) yet still need 20 more minutes to drain queues and reconcile data. By journey criteria, service restore happened; data recovery is incomplete.
- RTO must specify what service level counts as restored. If nodes merely restarted while p99 still breaches the SLO, do not declare RTO achieved.
- RPO is verified by final consistent data after recovery compared to operations confirmed prior to the incident. High availability does not prove zero data loss.

Therefore, reliability test reports should state outage duration, service recovery time, data recovery time, and RPO check results separately.

## 10. Common Mistakes When Reading Metrics

- **Reporting only error rate.** Hides whether errors clustered into one incident or scattered across many events.
- **Reporting only incident count.** Hides how long each incident lasted, how many requests were affected, and severity.
- **Reporting only total downtime.** Two systems with equal downtime can have vastly different incident frequencies and impact severity.
- **Failing to define start/end milestones.** Teams can calculate different downtime and MTTR for the exact same incident.
- **Counting multiple alerts as multiple incidents.** Group by root cause and an agreed impact window.
- **Lumping partial outages with total outages.** Segment by journey, tenant, region, and endpoint before aggregating.
- **Using MTTR without clarifying what R stands for.** State repair, restore, or recovery and the exact measurement timestamps.
- **Treating service restore as data recovery.** Reconcile confirmed writes, queues, replicas, and invariants after failover.
- **Excluding planned maintenance retroactively.** Exclusion rules must be published before the SLO window starts.

A sound report places error rate, incident frequency, and downtime side by side while stating scope, measurement window, severity, traffic, timestamps, and data evidence. Combining these metrics with SLIs/SLOs, fault injection, soak tests, failover, and RTO/RPO verification helps teams understand both error occurrence frequency and user impact, enabling them to prioritize fixes for the true root causes.
