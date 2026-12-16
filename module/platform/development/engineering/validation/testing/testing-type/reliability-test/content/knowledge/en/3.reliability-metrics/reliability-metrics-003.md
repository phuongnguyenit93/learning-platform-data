# How Time-Based and Request-Based Availability Differ

## Lesson Objectives

In reliability testing, Availability (service readiness to serve) can be measured from two perspectives: how much of the time the service is available, and how many valid requests are processed successfully. Both ways of measuring describe serviceability, yet they have different denominators, interpretations, and blind spots.

After this lesson, you will be able to:

- Explain and calculate *time-based availability* and *request-based availability*.
- Recognize why the same outage duration can yield very different request success rates depending on traffic volume.
- Choose appropriate SLIs, define denominators and success criteria, and set verifiable SLOs.
- Combine both measurements when testing dependency failures, overload, soak tests, fault injection, and failover.
- Read error budgets and interpret availability evidence alongside latency, data correctness, RTO, and RPO.

## 1. What Does Availability Measure?

Availability answers the question: when a user or dependent system needs a capability, is that capability ready for use? A running process or a server responding to a health check is not enough to prove a service is available. For example, if an API still returns HTTP 200 but cannot save orders because the database lost connectivity, the order-placement capability is still unavailable.

Before calculating availability, clearly define:

- **Measured capability:** login, data reads, transaction writes, or an entire user journey.
- **Measured target:** all users, a region, a tenant, an endpoint, or a request class.
- **Readiness conditions:** valid business outcome, response thresholds, reachability, and dependency conditions.
- **Measurement window:** one hour, one day, 7 days, or 30 days.
- **Data sources:** synthetic probes, logs/metrics/traces from live traffic, or a combination of sources.

If these conditions are not aligned, two teams can report two different availability percentages even while observing the exact same system.

## 2. Time-Based Availability

### 2.1. Definition and Formula

*Time-based availability* measures the fraction of time a service meets its availability criteria out of the total eligible observation time.

\[
\text{Availability}_{time} =
\frac{\text{Available duration}}{\text{Total valid observation duration}}\times 100\%
\]

If measured over a continuous window, it can be calculated as:

\[
\text{Availability}_{time} =
\frac{T_{window}-T_{unavailable}}{T_{window}}\times 100\%
\]

Where:

- `T_window` is the total duration of the measurement window after applying published exclusion rules.
- `T_unavailable` is the total duration during which the service fails to meet readiness criteria.

A periodic monitoring system can check using probes every few seconds or every minute. Each interval counts as available only if the probe verifies functionality against the defined criteria. Record the measurement resolution: a one-minute probe can miss a brief outage occurring between two checks.

### 2.2. Time-Based Calculation Example

Suppose a service is measured over 24 hours and has a total unavailable time of 5 minutes:

\[
\frac{1440-5}{1440}\times 100\% \approx 99.6528\%
\]

Thus, time-based availability for that day is approximately 99.65%. This calculation does not depend on how many users sent requests during the 5-minute outage. An outage at night and an outage during peak hours have the exact same impact on the time-based metric if their durations are equal.

### 2.3. Determining Unavailable Time

The team must define upfront what interval counts as unavailable. Examples:

- A probe cannot complete an end-to-end check transaction within the allowed time limit.
- The service cannot perform its essential function even if the health endpoint still responds.
- A region or user group exceeds an agreed error threshold.
- The system responds, but results are invalid according to business criteria.

Do not rely solely on process state. For an order-writing service, a suitable probe can create a test transaction, verify stored state, and clean up test data safely. If you only ping a TCP port, the check may report “available” while actual business functionality is broken.

**Advantages:** easy to relate to outage duration, maintenance windows, and uptime commitments; still measurable when user traffic is low or absent.

**Limitations:** a brief outage carries equal weight regardless of whether few or many users need the service; results depend on probe resolution and how an unavailable interval is defined. An aggregate metric can also hide a small region or rarely probed feature.

## 3. Request-Based Availability

### 3.1. Definition and Formula

*Request-based availability* measures the proportion of valid requests processed successfully out of the total valid requests received in the measurement window.

\[
\text{Availability}_{request} =
\frac{\text{Successful valid requests}}{\text{Total valid requests}}\times 100\%
\]

For example, out of 100,000 valid requests, 99,500 succeed:

\[
\frac{99\,500}{100\,000}\times 100\% = 99.5\%
\]

This metric reflects the ratio of operations that actually succeed weighted by occurred traffic. One minute of errors during peak hours can affect far more requests than one minute of errors during off-peak hours.

### 3.2. Defining Valid Requests and Successful Requests

This is the most critical part of a request-based SLI. The team must document the denominator and success criteria before collecting metrics.

**Requests included in the denominator** are typically valid requests that the service is responsible for handling. Malformed requests or errors where callers violate the API contract can be excluded if that rule is published consistently. Be cautious with HTTP 429: if the service actively rejects requests due to its own overload or capacity limits, those requests usually must be counted as unsuccessful from the user’s perspective.

**Successful requests** must be defined by observable outcomes. Depending on the capability, criteria may include:

- Completing within the published time limit.
- Returning accurate results and satisfying business postconditions.
- Persisting the transaction durably before confirming success.
- Neither creating duplicate data nor losing previously confirmed data.

An HTTP 2xx code can be a useful signal, though not always sufficient. If an API returns 200 with a body reporting a business failure or sends confirmation before data is safely persisted, status-code-only measurements will overestimate availability.

### 3.3. Choosing Counting Units and Handling Retries

A single user action may generate multiple attempts due to timeouts or retries. Therefore, decide whether you are measuring:

- **Request attempt:** each individual transmission to the service. Useful for observing load and communication-layer errors.
- **Logical operation:** one user business intent, regardless of multiple attempts. Reflects the final outcome received by the user.

Track both when retries can hide errors. For example, if the first transmission times out and the retry succeeds, the first attempt is still a request-layer failure while the logical operation may complete successfully. Counting only the final successful attempt overstates the reliability of the initial call path. Counting only attempts may understate the user’s final experience. Name SLIs accurately for their measurement unit to prevent confusion.

**Advantages:** reflects actual traffic and operation impact; can be sliced by endpoint, business type, region, and user group.

**Limitations:** no denominator when there are no requests; high-volume traffic can dominate aggregate results; ratios can shift by hour, seasonality, or endpoint mix. Request-based SLIs can also miss downtime when nobody sends requests.

## 4. Direct Comparison of the Two Measurement Approaches

| Criterion | Time-Based | Request-Based |
|---|---|---|
| Question | For what percentage of time is the service available? | What percentage of valid requests succeed? |
| Numerator | Duration meeting readiness criteria | Count of successful valid requests |
| Denominator | Total valid measurement duration | Total valid requests |
| Weighting | Each time unit weighted by duration | Each request weighted per counting rules |
| At zero traffic | Still measurable via probes or telemetry | No denominator to calculate request ratio |
| Sensitive to peak hours | Not directly tied to request count | Yes, higher traffic produces more requests |
| Common data sources | Synthetic probes, state events, periodic end-to-end checks | Logs, metrics, traces, or client/server telemetry |
| Blind spots | May overlook user count and load level during failure | May overlook zero-traffic intervals and be skewed by request mix |

The two indicators cannot directly substitute for each other. One answers a question about duration; the other answers a question about outcomes of generated requests.

## 5. Why Does the Same Incident Yield Two Different Ratios?

Suppose a service goes down for exactly 5 minutes in a 24-hour day. Time-based availability is always:

\[
\frac{1435}{1440}\times 100\% \approx 99.6528\%
\]

However, request-based availability depends on how many requests occur during those 5 minutes. Suppose the full day has 1,000,000 valid requests:

| Failure Time | Failed Requests in 5 Minutes | Successful Requests | Request-Based Availability |
|---|---:|---:|---:|
| Peak hour, 1,000 requests/min | 5,000 | 995,000 | 99.5% |
| Off-peak hour, 10 requests/min | 50 | 999,950 | 99.995% |

In this example, total daily requests are held at 1,000,000 to illustrate the effect of how many requests fall into the outage window. The exact same 5-minute downtime yields very different request availability. The time-based metric cannot express that difference; the request-based metric cannot fully show periods when no users sent requests.

The opposite situation can also happen: a service suffers only a few seconds of disruption, yet right during an enormous transaction burst. Time-based availability may stay very high while request-based availability drops sharply. That is why both perspectives are needed when evaluating services with variable load.

## 6. From Availability SLIs to SLOs and Error Budgets

A *Service Level Indicator (SLI)* measures one aspect of service quality. A *Service Level Objective (SLO)* sets a target for an SLI over a defined measurement window. Despite sharing the name “availability,” time-based SLOs and request-based SLOs require separate formulas and error budgets.

### 6.1. Time-Based Error Budget

For a time-based SLO of 99.9% over a 30-day window, the allowable unavailable time is:

\[
30\times 24\times 60\times (1-0.999) = 43.2\text{ minutes}
\]

| 30-Day Time-Based SLO | Allowable Unavailable Time |
|---:|---:|
| 99.9% | 43.2 minutes |
| 99.95% | 21.6 minutes |
| 99.99% | 4.32 minutes |
| 99.999% | 25.92 seconds |

### 6.2. Request-Based Error Budget

For a request-based SLO of 99.9%, the allowable failed request rate is 0.1% of valid requests in the window. With 1,000,000 valid requests, the corresponding error budget is 1,000 failed requests.

You cannot conclude that 43.2 minutes of downtime equals 1,000 failed requests. How many requests are affected depends on traffic at the time of the incident, whereas downtime minutes do not depend on traffic. If a team tracks both SLOs, report two separate error budgets and define action triggers when either nears exhaustion.

### 6.3. Example SLI/SLO Configuration

```yaml
service: order-api
window: 30d
slos:
  availability_time:
    indicator: eligible_time_meeting_end_to_end_readiness
    target: 99.9%
  availability_request:
    indicator: successful_eligible_logical_operations / eligible_logical_operations
    target: 99.9%
    count_service_throttling_as_failure: true
    count_client_invalid_requests: false
  latency:
    indicator: end_to_end_operation_latency
    percentile: p95
    target: <= 500ms
```

This is an illustrative example. Before applying it, align on how probes are constructed, how valid requests are identified, and how retries, timeouts, cancellations, 4xx/429 codes, confirmed transactions, and excluded maintenance windows (if any) are handled. Exclusion rules must be published upfront and applied consistently.

## 7. Choosing Measurement Methods by Service Type and Goal

**Time-based availability fits when:**

- You need to report outage duration or uptime for an always-on service.
- Traffic is low, highly variable, or includes intervals with zero requests.
- You want continuous readiness checks via probes independent of users.
- You need to measure detection time, failover time, and recovery time.

**Request-based availability fits when:**

- The service processes countable requests or transactions.
- You need to know the actual operation success rate and analyze by endpoint/business flow.
- Traffic varies hourly and you want request-weighted impact measurement.
- You need to test load capacity, rate limiting, and partial failures under realistic traffic.

For critical services, use both. Time-based SLIs detect loss of serviceability even when traffic is absent; request-based SLIs show how many operations are affected. Add latency SLIs to detect cases where requests succeed too slowly. Add correctness/consistency SLIs to detect cases where responses succeed with wrong data.

## 8. Control Points When Calculating Availability

### 8.1. Scope and Segmentation

A single system-wide aggregate percentage can hide incidents in a low-traffic region, tenant, or endpoint. Segment at least by critical capability, deployment region, user group, and operation type. When publishing a global rate, retain the ability to drill down to the failing segment.

### 8.2. Denominators and Invalid Traffic

Arbitrarily dropping failed requests from the denominator inflates success rates. For example, if an overloaded service returns 429s and the team excludes all 429s from the denominator, the SLI fails to reflect that users are being rejected. Conversely, client-malformed requests may not belong in the service’s availability failure count. Rules must be based on the measured component’s responsibility and agreed upon before testing.

### 8.3. Timeouts and Retries

Client-side timeouts can happen while the server continues processing. Measure outcomes from the caller’s viewpoint and reconcile server-side business state to catch late completions or retry-induced duplicates. Do not count only server responses if the caller already gave up or the operation failed to finish on time.

### 8.4. Health Checks and Synthetic Probes

Internal health checks can confirm a process is alive without verifying business functionality. Synthetic probes should exercise a representative journey and run from locations close to users. However, probes also need rate limits, test data, and cleanup mechanisms to avoid adding excess load or polluting real data.

### 8.5. Measurement Windows and Resolution

A 30-day SLO can obscure a severe outage lasting a few minutes. Therefore, beyond the SLO window, inspect minute/hour charts and shorter windows to pinpoint timing, scope, and recovery progression. For sampled time-based SLIs, probe frequency must be high enough to catch the outage durations the team cares about.

### 8.6. Technical Success vs. Business Success

HTTP 2xx, successful connections, or green health checks do not prove a transaction is correct. For write operations, success criteria should verify durable persistence, read-after-write visibility, uniqueness, and final state. Availability does not replace data correctness metrics.

## 9. Designing Tests for Both Types of Availability

Every test needs a hypothesis, background load, fault condition, measurement window, observed metrics, stop conditions, and recovery criteria. The table below suggests how to gather evidence.

| Scenario | Time-Based Measurement | Request-Based Measurement | Additional Checks |
|---|---|---|---|
| Controlled service stop | Unavailable start/end timestamps, total duration | Failed request count during outage | Alerts and detection time |
| Peak vs. off-peak failure | Compare unavailable duration | Compare failed request count and ratio | Segment by traffic and capability |
| Overload | Probe intervals failing criteria | Success rate, 429, 5xx, timeout | p95/p99, throughput, queue depth |
| Single dependency failure | Duration capability is impacted | Failed requests by dependent endpoint | Timeouts, retries, circuit breaker, backlog |
| Failover | Outage window from detection to stable functionality | Failed requests during region switch | Split brain, lost/duplicate transactions, RTO/RPO |
| Soak test | Total duration meeting criteria across the run | Success rate per time interval | Resource leaks, latency, and backlog trends |
| Zero traffic | Probes still verify readiness | No request denominator | Explicitly record “no traffic,” never default to 100% |

### 9.1. Failover Testing Example

Suppose an API runs across two serving regions. The team intentionally takes one region offline in a test environment:

1. Record baseline readiness and run steady background load.
2. Record the timestamp when fault injection begins.
3. Watch periodic end-to-end probes to determine the unavailable interval.
4. Collect live or test requests: total valid requests, successes, timeouts, 5xx, and 429s.
5. Record when the standby region absorbs traffic and when test transactions stabilize.
6. Reconcile confirmed transactions before, during, and after failover.
7. Compute time-based availability, request-based availability, detection time, and RTO; verify the recovery data point against RPO.

Pass criteria may include: functionality restored within RTO; request availability stays within allowable error limits; confirmed data is neither lost nor duplicated; no split brain occurs; and backlogs drain within bounds. Do not declare failover successful solely because probes turn green again.

## 10. Comprehensive Example: Order Service

An order service might show the following results over the same 30-day window:

- End-to-end probes meet criteria for 99.95% of total time.
- Out of 10,000,000 valid logical operations, 9,998,000 complete successfully: request-based availability is 99.98%.
- p95 latency of order placement is 420 ms, within the 500 ms SLO.
- 12 confirmed transactions failed to sync to the inventory service within the allowed deadline; this is a consistency issue requiring investigation despite high request availability.

These figures illustrate that high availability does not automatically prove latency, consistency, or recoverability meet requirements. Teams must read each SLI according to its exact definition and combine them to evaluate reliability.

## 11. Process for Selecting and Verifying SLIs

1. **Choose capability:** identify the critical journey or API to protect.
2. **Choose perspective:** measure readiness duration, request outcomes, or both?
3. **Define denominator:** total valid time or valid request set; state exclusion rules clearly.
4. **Define success:** check business outcomes, time limits, and data states.
5. **Choose data sources:** independent probes, request telemetry, or a combination.
6. **Set windows and targets:** SLO, alert thresholds, and corresponding error budgets.
7. **Inject controlled faults:** stop services, slow dependencies, overload, or trigger failover.
8. **Collect evidence:** timestamps, logs, metrics, traces, request counts, probes, and reconciliation data.
9. **Calculate and explain:** report time-based and request-based separately; segment results and note measurement limitations.
10. **Verify recovery:** inspect end-to-end functionality, backlog, consistency, RTO, and RPO.

## 12. Common Mistakes

- **Equating server uptime with capability availability:** misses dependency errors and business logic failures.
- **Using a single aggregate percentage:** masks errors in low-traffic regions or endpoints.
- **Counting request success solely by 2xx codes:** ignores wrong results or unpersisted writes.
- **Excluding 429s from the denominator during service overload:** artificially inflates request success rates.
- **Letting retries hide initial failures:** obscures call-path reliability and duplicate-operation risk.
- **Reporting 100% request availability with zero requests:** without a denominator, record missing data and use independent probes.
- **Converting downtime minutes into fixed failed request counts:** ignores actual traffic at the time of the incident.
- **Checking only availability after failover:** neglects data correctness, backlog, RTO, and RPO.

## 13. Completion Checklist

- [ ] Correctly explained the difference between time-based and request-based availability.
- [ ] Calculated both ratios from input data.
- [ ] Clearly defined the capability, measurement window, denominator, and success criteria.
- [ ] Specified handling for invalid requests, 429s, timeouts, retries, and cancelled requests.
- [ ] Tested high-traffic, low-traffic, and zero-traffic scenarios.
- [ ] Segmented by endpoint, region, or critical business flow.
- [ ] Linked SLIs to SLOs and error budgets using matching measurement units.
- [ ] Combined availability with latency, correctness/consistency, and RTO/RPO evidence.
- [ ] Preserved logs, metrics, traces, timestamps, and reconciliation results for re-verification.

Time-based availability tells you how long a service is ready; request-based availability tells you how many valid operations succeeded. Using accurate definitions and combining both measurements helps testing teams see both outage duration and real impact on traffic, leading to better-grounded reliability assessments.
