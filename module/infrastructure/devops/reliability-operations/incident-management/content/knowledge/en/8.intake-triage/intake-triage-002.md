# Verifying Whether a Reported Symptom Is Actually Occurring

> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chapter:** Intake and Triage

An alert transitioning to firing does not automatically prove users are experiencing an incident. A spike on a chart might reflect real errors, delayed data, a recently reset counter, a very small batch of requests, or a poorly defined measurement rule. Conversely, an overall dashboard can stay green while a specific region, tenant, or critical journey is failing.

In incident management, the intake responder needs to verify **whether the described symptom is actually occurring, where it is occurring, for whom, over what time range, and what evidence supports that conclusion**. This helps the response team separate real degradation from measurement noise while also recognizing when the observability system has lost visibility into the service.

This lesson sits within service incident management capabilities: detection, impact classification, Incident Command organization, investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvement, and drills. Symptom verification establishes a reliable factual foundation for all subsequent decisions.

## 1. Learning Outcomes

After completing this lesson, learners can:

1. Write a verifiable symptom statement that clearly specifies behavior, subject, environment, scope, and time.
2. Distinguish between a real incident, a valid alert without confirmed user impact, a false alert caused by measurement issues, and an observability gap.
3. Check metric semantics, time windows, denominators, freshness, continuity, and aggregation behavior.
4. Cross-check metrics against logs, traces, synthetic monitoring, real-user monitoring, and user feedback.
5. Evaluate evidence by segment and baseline, preventing aggregate figures from hiding affected cohorts.
6. Record conclusions alongside confidence levels, unknowns, and next verification steps.

## 2. How Should a Symptom Be Described?

A phrase like "the service is slow" is not specific enough to verify. Turn it into an observable statement:

- **Who or which component:** real users, a synthetic probe, an internal workload, or a downstream service.
- **Doing what:** logging in, searching, creating an order, paying, reading an API, or processing a message.
- **What was expected:** successful response, latency below threshold, data updated within deadline.
- **What was actually observed:** timeout, error code, incorrect result, dropped requests, or increased latency.
- **Where and when:** production/staging, region, tenant, version, endpoint, and time range with timezone.
- **Frequency and scale:** attempt count, failure count, total traffic, rate, and affected cohort.

Examples:

| Vague Description | Verifiable Description |
|---|---|
| "Login is broken" | "From 09:12 to 09:18 ICT, production login requests in region ap-southeast-1 saw HTTP 401 rate rise from a ~0.4% baseline to 12%; needs verification by tenant and app version." |
| "API is very slow" | "In the 5-minute window ending 09:18 ICT, p95 of the order-creation endpoint rose from 350 ms to 2.4 s; total request count and breakdown by region are under inspection." |
| "Monitoring is dead" | "Targets in the checkout group have had no new scrape samples for 6 minutes; service state cannot be confirmed from this metrics source." |

The third description intentionally avoids concluding that the service is broken. It states accurately what is known: the observation source is not providing fresh data.

### Distinguishing Five Assessment States

| Assessment State | Meaning | Action |
|---|---|---|
| **Symptom confirmed** | Strong evidence that unexpected behavior occurred | Record scope and route forward for investigation/response |
| **Symptom likely** | Multiple consistent indicators, though a key verification check is still missing | Continue gathering evidence; keep assessment provisional |
| **Not observed yet** | Checked within a specific scope without seeing the symptom | Explicitly record checked scope, time, and test limitations |
| **Measurement/alert artifact** | Alert condition stems from a query, data, or measurement flaw | Document evidence and route/fix the monitoring issue per process |
| **Observability gap** | Insufficient reliable data to confirm or refute the symptom | Escalate the observability gap; seek independent sources |

"Not observed" does not mean "not happening." A test covering only one region, one account, or one request type cannot rule out issues in other segments. Similarly, an alert can be technically valid—for example, CPU exceeding a threshold—without proving user journeys are degraded. Record **alert condition validity** separately from **service symptom existence**.

## 3. Systematic Verification Workflow

### Step 1 — Lock In the Statement to Verify

Write one short sentence following this pattern:

> During [time range], [subject/segment] performing [action] in [environment/location] experienced [actual outcome], differing from [expectation/baseline].

Link that statement to the alert ID, ticket, or user report. If multiple symptoms exist, separate them into distinct statements. For instance, "login failing" and "homepage loading slowly" may be related, but each must be verified independently before merging.

### Step 2 — Read the Measurement Semantics Correctly

Before trusting a chart, identify:

- **What** the metric measures, its unit, and where it is emitted.
- Whether the metric is a counter, gauge, histogram, or summary.
- Which labels identify service, endpoint, region, status code, tenant, or version.
- Whether the value is a sum, average, ratio, percentile, or rate of change.
- What the evaluation window and alert threshold are; how many consecutive evaluations the alert requires.
- Whether missing data is treated as zero, null, stale, or firing by the configuration.
- Whether the query excludes canceled requests, health checks, or internal traffic.

For example, "error count increased" might just mean total errors grew because traffic grew. Conversely, "error rate increased" can swing wildly when there are only a few requests. Look at absolute error count, total requests, and error rate together.

### Step 3 — Verify Data Freshness and Continuity

Check the timestamp of the latest sample, scrape gaps, ingestion delay, exporter/collector health, and label changes. For counters, check for resets caused by process restarts or instance churn. For gauges, verify whether the source stopped updating while retaining an old value.

If a data series disappears, never replace missing values with zero. Zero means measured with no events; missing means no reliable measurement exists. Those two states lead to different conclusions.

Also check clock alignment across hosts, collectors, and storage backends. Clock skew can make logs, traces, and metrics appear unrelated even when describing the same request.

### Step 4 — Find Independent Evidence

Cross-check at least one source whose collection mechanism is independent from what triggered the alert, when possible:

- Service metrics with external synthetic checks.
- Dashboards with logs carrying a request ID.
- Downstream traces with client-side error reports.
- Internal monitoring with customer support feedback.
- Health endpoints with a controlled business transaction.

Two dashboards backed by the same collector and same metric are not two independent sources. An alert and a chart built from that exact same query are likewise not two separate confirmations.

### Step 5 — Segment to Avoid Masking

Compare across relevant dimensions: region, availability zone, tenant, version, endpoint, client type, authentication method, or request class. Inspect both succeeding and failing cohorts to spot differences.

System-wide numbers can look healthy when a small segment is broken. For instance, 2% of global requests might fail while 100% of requests in one region or for one customer group fail. When segmenting, protect sensitive data and avoid high-cardinality queries that overload the observability system.

### Step 6 — Reproduce Safely Under Control When Needed

If a check can be run safely, retry the exact journey, endpoint, region, and relevant conditions. Record the request ID, timestamp, outcome, latency, and environment. Prefer synthetics or approved test accounts. Do not generate heavy load, run destructive tests in production, repeat transactions that create real payments or orders, or use payloads containing personal data.

One successful test only proves that specific attempt succeeded. It does not refute intermittent failures, tenant-specific bugs, or load-dependent errors. If impactful testing is needed, hand over to an owner with proper authority and runbooks.

### Step 7 — Conclude with Boundaries and Set Next Steps

Document the assessment state, supporting evidence, contradicting evidence, checked scope, remaining gaps, and who owns the next check. Set a review time if the signal is still evolving.

Do not wait until every unknown is resolved before reporting. When potential impact is severe, pass provisional information to the Incident Commander per procedure, clearly marking facts versus hypotheses.

## 4. Verifying Metrics: Avoiding Misreading Numbers

### Error Rates Need a Denominator

Suppose the system exposes a counter metric for total requests by status code. Two quantities must be inspected together: the failing request rate and the total request rate:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
~~~

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

The error ratio can be computed by dividing the two corresponding quantities. Metric names and labels here are illustrative; real systems may use different metrics or labels.

If errors rise from 1 to 10 requests per minute while total traffic grows from 100 to 10,000 requests per minute, the error rate actually dropped. Conversely, 5 errors out of 5 requests is 100% but does not reveal the scale of impact. Always record count, denominator, and rate.

### Percentiles Must Be Read Alongside Traffic Volume

For histograms, a p95 query may look like:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Percentiles at very low traffic can fluctuate sharply. If a window has only a few requests, p95 is not a stable representation of typical user experience. Check request count, latency distribution, and multiple consecutive windows. Do not mechanically replace p95 with an average; averages can also hide a slow subset of requests.

### Check Counter Resets and Data Gaps

Counters can drop back to low values when processes restart. Use the appropriate rate function in your metrics system to handle resets; inspect restarts and instance counts over the same period. A sudden drop to zero on a chart may be a restart or data loss, not necessarily traffic actually disappearing.

For data aggregated across multiple instances, verify whether the query aggregates in the right order. Computing rate after summing counters can produce wrong results when individual counters reset; in Prometheus, you normally apply rate to each series first and then sum.

### Read Alerts by Window and Firing Conditions

An alert may require crossing a threshold over multiple evaluations, include a pending period, or evaluate a longer window than the chart currently open. Check the original rule, when it started firing, when data was recorded, and when the notification reached the on-call responder. This distinguishes a late-starting incident from a delayed alert notification.

## 5. Cross-Checking Logs, Traces, and User Monitoring

| Source | What Can It Confirm? | Limitations to Keep in Mind |
|---|---|---|
| **Metrics** | Trends, rates, volume, latency, saturation | Aggregation can hide segments; metrics may be stale or mislabeled |
| **Application logs** | Specific errors, exceptions, request IDs, business messages | Logs may be sampled, dropped, redacted, or inconsistently emitted |
| **Distributed traces** | Which services a request traversed, which span was slow/failing | Sampling may drop failing traces; missing traces do not prove no errors |
| **Synthetic monitoring** | A scripted test journey from defined locations and conditions | Does not represent all users, tenants, devices, or load |
| **Real-user monitoring (RUM)** | Real client-side experience and user segments | Depends on SDK, consent, sampling, client networks, and data quality |
| **Support/user reports** | Behavior real users actually encounter | Often lack request IDs, exact timestamps, or denominators |

When using logs, search by time range and correlation ID; compare event time with ingestion time. Avoid concluding from one isolated log line without verifying whether the request failed on the client or succeeded on retry.

When using traces, inspect both parent and child spans. A downstream timeout span may be where the error surfaces, while the cause lies in connection pooling, DNS, or a further dependency. Record trace IDs and span IDs so investigators can reopen the evidence. If trace sampling did not capture errors, check logs or metrics instead of treating "no traces found" as disproof.

Synthetic probes should be read alongside location, frequency, script version, DNS resolver, test credentials, and runner health. A broken runner can fail every probe executed on it. A single failing probe while independent probe locations succeed may be a measurement-path issue; still verify before dismissing.

## 6. Baselines, Controls, and Time Ranges

Not every service shares the same "normal" threshold. Compare against an appropriate baseline:

- Same day of week and time of day if traffic is cyclic.
- Same region or comparable tenant group.
- Same application version and request type.
- The period immediately preceding the event, while avoiding using an already degraded period as baseline.
- Published SLO/SLI targets, if any, and the team's operational thresholds.

Use both short windows to catch rapid changes and long windows to spot trends. Mark deployments, configuration changes, traffic shifts, maintenance, or measurement rule changes. Temporal coincidence is an investigation lead, not proof of causation.

### Time Normalization

Store event timestamps in UTC or with an explicit timezone offset. Distinguish:

- **Event time:** when the request or event actually occurred.
- **Ingestion time:** when the observability system received the data.
- **Alert time:** when the rule evaluated the condition and changed state.
- **Notification time:** when the on-call responder received the alert.

When comparing sources, use one consistent time range and account for ingestion lag. If logs arrive 90 seconds late, a search covering only the latest moments may miss the very request in question.

## 7. Post-Verification Decision Matrix

| Evidence | Assessment | Recommended Action |
|---|---|---|
| Multiple independent sources confirm failing behavior in a scope | Symptom confirmed | Hand forward with confirmed scope and timeline |
| One reliable source shows errors; other sources lack sufficient data | Symptom likely or observability gap | Keep assessment provisional; seek independent measurement |
| Alert firing, but query uses wrong unit/label or data is stale | Measurement/alert artifact with evidence | Document signal cause; route to monitoring owner |
| Only one probe fails while others are healthy and runner has issues | Possible measurement error; verify runner | Inspect runner, safely rerun probe, monitor real journeys |
| Metrics look fine, but user reports are consistent for one tenant | Symptom likely/confirmed per user evidence and targeted check | Segment by tenant and client; do not rely on aggregates |
| No metrics, logs also missing, users report errors | Observability gap with impact signal | Escalate both potential service incident and telemetry loss |

Apply the **false positive** label only when evidence shows the alert condition does not reflect the phenomenon the rule was designed to detect—for instance, a query using the wrong unit or stale data treated as current. If the metric is accurate but no user impact is seen yet, describe it precisely: "metric condition occurred; journey degradation not yet confirmed." This preserves useful information for SREs and SLO owners.

## 8. Practice Scenarios

### Scenario A — p95 Spikes in a Very Low-Traffic Window

An alert reports search endpoint p95 jumped from 400 ms to 4 seconds. On inspection:

- The 5-minute window had only 3 requests.
- One request was a synthetic probe from a runner experiencing abnormal DNS lookup latency.
- The remaining requests and RUM show no latency increase.
- Overall request count is far below peak hours.

**Sound conclusion:** p95 over a tiny sample window is not representative of broad user experience; there is one anomalous probe worth checking. There is insufficient evidence to declare widespread search service degradation. Record the probe, runner, trace ID, and sample count, and continue watching independent sources.

Do not close the alert merely because RUM looks normal: the endpoint might still fail for an unsampled user group. Nor should you declare a broad incident based solely on one percentile from three samples.

### Scenario B — Global Dashboard Is Green While One Cohort Fails Login

The overall HTTP 5xx alert is not firing. Support receives multiple reports from customers in `eu-west-1` unable to log in. Initial checks show:

- Global request count looks normal.
- One tenant group in `eu-west-1` has a sharp rise in HTTP 401s.
- Errors began after a new client version was released to that group.
- Synthetics using a global test account still succeed.

**Sound conclusion:** there is a real symptom in a specific segment, even though the overall 5xx dashboard missed it. Verify what 401 means in the login flow, tenant/version segmentation, and client behavior. Synthetics did not cover the affected cohort and therefore do not refute user reports.

### Scenario C — Metrics Disappear While Users Report Errors

Checkout targets have no new scrapes for 7 minutes. At the same time, support reports customers cannot complete orders. Application logs also show an ingestion gap.

**Sound conclusion:** service state cannot be verified from current observability; there is an independent user impact signal. Record this as an observability gap and notify coordination based on risk. Check collectors, networking, and alternative measurement sources. Never turn missing values into zero or close the alert as recovered.

## 9. Evidence Recording Template

Use the following short template in the incident ticket. Each entry should link to an accessible query or data source:

~~~yaml
symptom_statement: "Production checkout timeouts in region ap-southeast-1"
time_window:
  start: "2026-12-01T02:12:00Z"
  end: "2026-12-01T02:18:00Z"
  timezone_display: "ICT (UTC+7)"
scope_checked:
  environment: production
  region: ap-southeast-1
  journey: checkout
observations:
  - source: "HTTP metrics"
    finding: "Timeout rate increased; request count and denominator verified"
    evidence_link: "Dashboard/query URL in the real incident"
  - source: "Synthetic"
    finding: "Two independent checks failed"
    evidence_link: "Probe result URL"
contradicting_evidence:
  - "Other regions have not shown the same symptom yet"
assessment: symptom_confirmed
confidence: medium
limitations:
  - "Full list of affected tenants not yet determined"
next_check:
  owner: "Checkout on-call"
  action: "Segment by tenant and cross-check trace IDs"
  due: "Per incident update cadence"
~~~

The values in the template illustrate structure only. Replace timestamps, environment, links, and owner with real incident data; never copy hypothetical details into operational records.

When reporting verbally, you can use this structure:

> "Confirmed [symptom] within [scope] since [time]. Evidence includes [source 1] and [source 2]. [Source/cohort] has not been checked or shows different results. Current assessment is [state, confidence]. Next step is [verification check], owner [role]."

## 10. Reasoning Pitfalls to Avoid

| Pitfall | Why It Is Wrong | How to Fix |
|---|---|---|
| Alert firing means outage | An alert measures a specific condition, not the whole experience | Verify symptom and impact separately |
| Green dashboard means no errors | Aggregation and sampling can hide segments | Break down by region, tenant, endpoint, and client |
| No logs/traces means requests did not fail | Sampling, ingest lag, or collector drops may be hiding them | Check pipeline health and other sources |
| High error rate always means large impact | Denominator may be tiny | Inspect request count, ratio, and journey criticality |
| One successful test disproves an incident | Faults may be intermittent or conditional | Repeat safe checks and segment properly |
| Two rising charts equal two independent proofs | They may share the same source and query | Identify the data lineage of each measurement |
| Correlation with a deploy proves the deploy caused it | Other changes or coincidence may be involved | Record as hypothesis and test with evidence |
| Missing data is treated as zero | Missing says nothing about actual values | Keep unknown/stale status and investigate telemetry |
| Closing the alert when firing stops | Alert may auto-resolve while journeys remain broken | Verify user behavior and recovery criteria |

## 11. Self-Check Exercises

**Question 1.** An alert reports 95% CPU for 10 minutes. Request latency and error rate dashboards look normal. Can you conclude the service is having an outage?

**Suggested answer:** Not yet. The alert proves the CPU rule condition occurred if the data is valid. Check which workloads saturation affects, trends, queues, latency, errors, and SLOs. This may be an impending risk or an internal performance issue that has not yet produced user symptoms.

**Question 2.** A dashboard shows a 0% error rate, but the latest sample timestamp is 12 minutes old. Does this confirm the service is healthy?

**Suggested answer:** No. Stale values are not current observations. Record stale data, inspect the collector, and cross-check another source.

**Question 3.** Login synthetics pass in three regions, yet customers of one tenant continuously report errors. What is the next step?

**Suggested answer:** Inspect that tenant, credential type, client version, policy, and routing path. Synthetics only represent their configured account and path.

**Question 4.** A 5xx alert spikes right after a deploy. Should you announce "the deploy caused an outage"?

**Suggested answer:** Not yet. You can state "5xx increased after the deploy timestamp; the deploy is a hypothesis under verification." Compare versions, new/old instances, request paths, and concurrent changes.

## 12. Verification Completion Checklist

- [ ] A symptom statement with subject, behavior, scope, and time has been written.
- [ ] Alert validity is separated from whether the service symptom actually occurs.
- [ ] Metric, unit, labels, window, threshold, and denominator have been checked.
- [ ] Data freshness, gaps, resets, and ingestion lag have been verified.
- [ ] Appropriate independent sources were cross-checked, noting any shared pipelines.
- [ ] Data was segmented along dimensions that could change the conclusion.
- [ ] Baselines and test limitations were considered.
- [ ] Contradicting evidence and unknowns were documented.
- [ ] An appropriate assessment state and confidence level were chosen.
- [ ] An owner and next verification check are assigned; coordination was notified if risk requires.

**The output of verification** is a bounded conclusion traceable to evidence, with unknowns explicitly stated. That conclusion enables the incident team to decide whether to investigate, mobilize, or continue observing with a shared understanding of data certainty.
