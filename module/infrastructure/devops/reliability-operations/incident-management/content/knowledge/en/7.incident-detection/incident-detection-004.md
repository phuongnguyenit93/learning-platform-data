# Detecting Partial Failures and Silent Degradation

> **Chapter:** Incident Detection  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Focus:** Detecting when a service is still "running," yet a subset of users, business flows, data, or deployment regions is failing; then assessing impact, activating response, and verifying recovery with user-side evidence.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **total outage**, **partial failure**, **silent degradation**, and **brownout** by real-world impact.
2. Recognize how failures are masked by health checks, HTTP 200/202 codes, averages, system-wide error rates, or fallbacks.
3. Segment affected cohorts by **journey, region, tenant, version, provider, shard, and time window** without creating metric labels with unbounded cardinality.
4. Design SLIs and alerts for **business success, tail latency, correctness, data freshness, and asynchronous completion**.
5. Organize triage, Incident Command, communication, mitigation, and recovery verification for incidents where most of the service still looks normal.
6. Feed detection blind spots into runbooks, blameless postmortems, and response drills.

## 2. A Service That Is "Up" Can Still Be Broken

An e-commerce platform has 20 pods all `Ready`, CPU under 40%, `GET /health` returning 200, and a global HTTP error rate near zero. Yet:

- Users in one network region cannot log in because routing to the identity provider is broken.
- 3% of customers on a new app version find the checkout button unresponsive due to a JavaScript bug.
- The order API returns 202, yet 30% of transactions through one partner are not confirmed before the deadline.
- Reporting data still displays, but is 4 hours stale because a consumer stopped updating.
- The system falls back from personalized recommendations to generic ones; the page loads fast, yet key results are missing.

Each case is a **potential user-impacting incident** even without total service loss. Detection must start with *"Which users cannot do what, to what degree, and since when?"* rather than asking only *"Which server died?"*.

### 2.1. Key Concepts to Distinguish

| Concept | Characteristics | Example | Why Easily Missed |
| --- | --- | --- | --- |
| **Total outage** | Most or all critical journeys are unusable | Payment API unreachable across all regions | Usually obvious in availability metrics; easier to detect |
| **Partial failure** | Only a subset of requests, users, dependencies, or features fails | Only transactions via provider B time out | Service-wide aggregates mask it |
| **Silent degradation** | Experience or outcomes degrade while current monitoring signals fail to reflect it | HTTP 200 with wrong or stale data | Health checks, error codes, logs, and alerts stay green |
| **Brownout** | Service stays up with reduced quality/features, sometimes intentionally to protect the core | Disabling product recommendations under overload | Fallbacks hide the missing important functionality |
| **Gray failure** | One observer sees errors while another sees normal behavior; distributed components hold inconsistent views | Clients time out over one network path while servers log success | Inspecting from a single vantage point yields wrong conclusions |

These concepts can overlap: a prolonged partial failure where the system still reports healthy is a silent degradation. "Silent" describes an **observability blind spot**, not an absence of user symptoms.

### 2.2. Viewing Along Three Axes

1. **Scope:** entire service, one region, one shard, one tenant, one device type, one version, one partner.
2. **Degradation mode:** complete error, very slow processing, wrong result, missing data, stale result, fallback-only.
3. **Timing:** brief spike, periodic recurrence, peak-load only, low-grade trickle, post-deploy, or stepped rollout failure.

Effective triage attaches all three axes to the incident summary: *"Since 09:12, Android v5.4 users in region-a fail to complete SSO login within 30 seconds; web and other regions show no similar errors."*

## 3. Mechanisms That Cause Partial Failures in Distributed Systems

| Mechanism | User-Visible Symptom | Detection Signals to Inspect | Common Traps |
| --- | --- | --- | --- |
| **Version skew / canary / feature flag** | Only users in the new rollout cohort see errors | SLIs by version, rollout cohort, client errors | Small cohort traffic masked by global averages |
| **Single availability zone or shard fault** | A subset of tenants times out or sees divergent data | Request success/latency by zone, shard, ownership | Load balancer keeps routing through healthy zones |
| **Partial dependency failure** | Only payments via one provider or OTP emails fail | SLIs by dependency/provider, callbacks, response codes | Main service dashboard stays 2xx |
| **Stuck asynchronous processing** | API returns "accepted," but final result never arrives | Completion rate, pending record age, queue lag, DLQ | Queue depth stays flat because consumer acked erroneously |
| **Stale cache or lagging read replica** | Pages load, but content is outdated or wrong | Freshness, source-to-replica lag, reconciliation | HTTP 200 and low latency create a healthy illusion |
| **Retries/fallbacks masking errors** | Users wait longer, see default data, or get charged repeatedly | Retry counts, fallback rate, tail latency, business outcomes | Final success rate stays high while cost and risk climb |
| **Local network/certificate/DNS fault** | Only one ISP/region/device fails to connect | RUM, external multi-vantage probes, TLS/DNS errors | Synthetics inside the same data center stay green |
| **Correctness / data bugs** | Wrong amounts, mismatched states, missing records | Reconciliation, invariants, domain events | No exceptions, no 5xx |
| **Peak-hour capacity shortfall** | Overall p95 looks normal while long-wait users increase | Tail latency, queue wait, saturation, completion time | Average latency hides long-tail distributions |

**Operational takeaway:** use both user-facing and causal signals. Alerts do not always originate from HTTP errors; they can fire on uncompleted transactions, data age past thresholds, rising fallback rates, or reconciliation mismatches.

## 4. Starting from Journeys and Defining "True Success"

### 4.1. Journey-Based SLI Design

For each critical journey, answer:

- **Where does the journey begin?** Clicking pay, submitting an order request, logging in from the app, or scheduled report execution?
- **When is it complete?** Receiving an API response, or reaching a real final business state?
- **What does success mean?** Accurate data, proper permissions, complete records, and on-time delivery?
- **What is the valid request set?** Are wrong-password attempts, bots, test jobs, and user-initiated cancellations included?
- **What about overdue async operations?** You need a way to mark `bad` past the deadline rather than leaving `pending` forever and hiding failures from the denominator.
- **Which cohorts matter?** Regions, tenants, app versions, provider types, transaction methods.

Useful SLIs:

| SLI | Illustrative Definition | Failure Mode Caught |
| --- | --- | --- |
| **Completion** | Ratio of valid checkouts with confirmed orders within 2 minutes | HTTP 202 with stuck checkout |
| **Correctness** | Ratio of records reconciling accurately on amount, owner, status | HTTP 200 with wrong data |
| **Latency good-event ratio** | Ratio of search operations returning useful results within 800 ms | One cohort experiencing extreme slowness |
| **Freshness** | Ratio of data updates available within 5 minutes of source | Pipeline running while data lags |
| **Cohort availability** | Ratio of valid logins succeeding per `app_version`/`region` | Rollout breaking a small group |
| **Degradation/fallback** | Ratio of sessions served via fallback versus full experience | Feature silently lost despite HTTP 2xx |

Deadlines and thresholds here are **illustrative only**. Select them based on business value, commitments, operational history, and acceptable error margins.

### 4.2. SLIs, SLOs, and Denominators

For a ratio measurement:

\[
\text{Good SLI}=\frac{\text{valid operations meeting all conditions}}{\text{total valid operations}}
\]

Suppose the SLO is 99.9% of checkout operations confirmed on time over 30 days. If 1,000 operations via one payment method have 200 overdue operations, **that cohort's SLI = 80%**. Meanwhile, the whole system may have millions of successful operations via another method. Never rely solely on global SLIs to conclude every cohort is healthy.

**Burn rate** measures how fast the error budget is being consumed:

\[
\text{Burn rate}=\frac{\text{observed error rate}}{1-\text{SLO target}}
\]

With a 99.9% SLO, a 1% failure rate equals 10× the allowed average error budget rate. Even so, calculating burn rate on small cohorts needs sufficient samples and careful interpretation; severity also depends on scale and criticality and cannot be decided from burn rate alone.

## 5. Why Global Dashboards Easily Mislead

### 5.1. Global Error Rates Can Mask Local Incidents

Suppose in 10 minutes there are:

| Cohort | Valid Operations | Failed | Success Rate |
| --- | ---: | ---: | ---: |
| **Cohort A (majority of traffic)** | 99,000 | 0 | 100% |
| **Cohort B (one payment method)** | 1,000 | 300 | 70% |
| **Total** | **100,000** | **300** | **99.7%** |

**99.7% system-wide** may not stand out when operations displays one big headline number, yet **30% of Cohort B users are failing**. The global ratio may stay within overly loose alert thresholds or fail to reflect Cohort B's importance.

When monitoring multiple cohorts whose traffic shares shift over time, aggregate comparisons suffer from **traffic-mix bias**: overall rates can appear to improve simply because a healthier cohort grew in share, even while individual cohorts worsen. Always compare the same cohort before and after changes, and track denominator shifts.

### 5.2. Averages and Percentiles Have Blind Spots Too

Suppose 98% of requests finish in 100 ms while 2% wait 30 seconds. **p95 still sits inside the 100 ms bucket**, even though 1 in 50 users waits terribly long. p99 may reveal the problem, yet service-wide p99 can still hide a low-traffic cohort.

Use one or more complementary measures:

- **Ratio of requests exceeding an experience threshold**, e.g., searches taking over 1 second.
- **Client-side timeout rate**, not just server duration of completed requests.
- **p95/p99 by key cohort** with reliable sample counts.
- **Uncompleted operation count**, without dropping "pending" requests from the math.
- **Queues, age of oldest record**, update lag, and backlog size.

Percentiles across different request sets cannot be averaged to get a global percentile. With Prometheus histograms, **aggregate buckets properly before computing percentiles**, and remember they are bucket-dependent approximations.

### 5.3. Health Checks, Readiness, and Retries Do Not Guarantee Business Correctness

- `/health` returning 200 may prove only that the process is alive.
- `readiness` may pass on each pod while a dependency used by a secondary feature is broken.
- A request succeeding after four retries may **exceed the user's deadline** and amplify load on dependencies.
- Fallbacks can keep an API returning data while stripping core capabilities.
- Fast cache hits can serve **stale or inconsistent** data.
- Workers can ack messages without updating business state, keeping queue depth at 0.

Hence, `health` is a necessary technical signal for operations, **not** a complete check of user experience.

## 6. Multi-Layer Observability Detection

```mermaid
flowchart LR
    A[User Journey] --> B[SLI by Affected Cohort]
    A --> C[RUM and Client Errors]
    A --> D[Multi-Vantage Synthetics]
    B --> E{Degradation Symptoms?}
    C --> E
    D --> E
    E -- Yes --> F[Assess Impact and Urgency]
    E -- Unclear --> G[Check Telemetry Reliability]
    G --> H[Business Events, Reconciliation, Partner Reports]
    H --> F
    F --> I[Metrics, Logs, Traces, Deployment Changes]
    I --> J[Mitigate per Incident Command]
    J --> K[Re-measure SLI, Synthetics, Backlogged Data]
```

| Source | What It Detects | How to Use Effectively |
| --- | --- | --- |
| **Service SLIs/metrics** | Failures, latency, cohort errors, saturation | Measure rates and scale per journey; guard denominators |
| **RUM/client telemetry** | JavaScript errors, slow page loads, device timeouts | Slice by region, platform, version; note missing telemetry when pages fail to load |
| **Synthetic/black-box** | Broken journeys during low real traffic | Run from multiple regions/networks; verify final content instead of status codes alone |
| **Structured logs** | Retry decisions, timeouts, schema mismatches, business states | Correlate with trace ID, version, route, region; scrub sensitive data |
| **Distributed traces** | Slow dependency/shard, cumulative latency | Trace slow/failing operations; account for sampling and async flows |
| **Business events/reconciliation** | Unfinished transactions, missing records, wrong amounts/states | Check invariants, mismatch rates, residual backlog |
| **Support/partners** | Single-cohort failures or issues outside observability boundaries | Capture symptoms, timestamps, evidence; verify independently |
| **Telemetry health** | Exporters/probes/collectors not sending data | Expose blind spots; never infer "green" from empty data |

### 6.1. Choosing Meaningful Cohorts

Commonly useful slicing dimensions: `service`, `environment`, `region`, `availability_zone`, normalized `http.route`, `app_version`, `platform`, `provider`, and safely grouped key tenant tiers.

Do not put `user_id`, `request_id`, `trace_id`, emails, tokens, URLs with IDs, or transaction payloads into **metric labels**. Those inflate cardinality, costs, and data-exposure risks. For single-tenant issues, use permissioned log/trace lookup tools or predefined tenant tiers rather than storing every tenant ID as a time-series label.

**Choosing cohorts does not mean alerting on every label combination.** Alert only on cohorts with clear operational ownership, limit dimensions, and keep drill-down dashboards for investigation. Every alert must have an owner and a runbook.

### 6.2. One Green Source Does Not Refute Other Signals

When synthesizing sources:

1. Verify whether **telemetry is still fresh** or stopped emitting.
2. Check whether time windows across sources are aligned.
3. Evaluate **denominators**, sampling, missing traffic cohorts, and clock quality.
4. Remember sources measure different things: HTTP 200, business confirmation, client experience, or synthetic checks.
5. Rely on **independent evidence** to confirm impact rather than requiring every dashboard to turn red.

Example: RUM reports a login loop on one device, the API reports 200, and desktop browser synthetics stay green. Test the login flow on that exact version/device before dismissing the report.

## 7. Specific Detection and Alerting Techniques

### 7.1. Per-Cohort Error Rates

Assume instrumentation emits `checkout_attempts_total` **once per valid checkout operation**, with `result="good"` or `result="bad"` and `provider`. Operations pending past deadline must be classified appropriately instead of disappearing from the denominator.

```promql
# Checkout failure rate by provider over 10 minutes.
sum by (provider) (
  increase(checkout_attempts_total{result="bad"}[10m])
)
/
sum by (provider) (
  increase(checkout_attempts_total[10m])
)
```

```promql
# Count of failed checkouts by provider in the same window.
sum by (provider) (
  increase(checkout_attempts_total{result="bad"}[10m])
)
```

Pair the error rate with **failed operation count and total sample size**. For instance, a 50% error rate across 2 requests requires different handling than 30% across 5,000 requests. For critical low-traffic journeys, a single failure with credible proof may still warrant urgent coordination; never use sample minimums to dismiss rare severe incidents.

Example alert logic condition (illustrative, not a production rule):

```text
Over 10 minutes:
  checkout_error_rate{provider} > 5%
  AND checkout_attempt_count{provider} >= 100
  AND failure persists for >= 2 consecutive evaluations
=> Send alert to on-call to verify impact.

Exception:
  if correctness / duplicate charge / data loss occurs
  => follow urgent policy path regardless of small sample size.
```

The 5%, 100-sample, and consecutive-evaluation figures are illustrative; actual configuration depends on SLOs, cadence, sample volume, cohort criticality, and real noise levels.

### 7.2. Detecting Threshold-Exceeding Latency from Histograms

Assume histogram `http_request_duration_seconds_bucket` and `http_request_duration_seconds_count`, with `route` and `region` labels. Ratio of requests taking **over 1 second**:

```promql
1 -
(
  sum by (route, region) (
    rate(http_request_duration_seconds_bucket{le="1"}[5m])
  )
  /
  sum by (route, region) (
    rate(http_request_duration_seconds_count[5m])
  )
)
```

Notes:

- Bucket `le="1"` exists only if the histogram was configured with a 1-second boundary.
- The result measures **server-instrumented** duration and excludes frontend, network, retry, or client timeout overhead.
- Verify measurement method, sampling, and sample count; zero-denominator windows do not yield trustworthy ratios.
- If users require "completion under 3 seconds," measure the **full journey** at the client or via appropriate business events.

### 7.3. Detecting Stale Data

For periodic data pipelines, a gauge `pipeline_last_success_timestamp_seconds` holding the **Unix timestamp** of the last successful data update (exported continuously) gives the age since last success:

```promql
time() -
max by (pipeline, region) (
  pipeline_last_success_timestamp_seconds
)
```

If this exceeds the business threshold (e.g., 15 minutes) when the pipeline is expected to update every 5 minutes, a freshness alert can fire. Track **missing metric series** separately via scrape/expected-target checks: if the exporter stops emitting, `time() - gauge` loses data and **will not fire a stale alert on its own**.

For batch data, also track `batch_expected_count`, `batch_received_count`, watermarks, unreconciled record counts, or latest source data timestamp. "Job succeeded" may only mean the process exited cleanly without proving complete output.

### 7.4. Detecting Fallback Rates and Retries Masking Errors

When an API falls back to default results, record:

- `feature_requests_total{mode="normal|fallback"}`.
- `retry_attempts_total{dependency="..."}` and added latency from retries.
- `fallback_reason` as a bounded set of reasons (e.g., `timeout`, `dependency_unavailable`).
- Actual outcome metrics: did users complete their task, and was the result accurate/complete?

When `fallback_rate` rises while HTTP 5xx stays low, determine whether fallback is **acceptable under the quality contract** or is masking severe degradation. Avoid calling the system "healthy" when only minimal degraded functionality remains.

### 7.5. Change Tracking and Anomaly Checks

Alongside static thresholds, use baselines by hour-of-day, day-of-week, and feature usage rates:

- Compare current SLIs against the same time window or **comparable cohorts**.
- Annotate deploys, config/feature-flag changes, routing updates, certificates, and partner versions.
- Monitor throughput or conversion drops **alongside incoming request volume** to distinguish natural demand dips from broken features.
- Do not rely on automated anomaly detection alone to page; define explicit impact criteria and routing paths.

**All PromQL queries above illustrate measurement intent only.** Before production use, validate actual metric/label names, single-counting of logical operations, missing samples, counter resets, minimum sample sizes, alert windows, and behavior when telemetry stops arriving.

## 8. Asynchronous Failures: A Common "Silent" Degradation

In asynchronous flows, the API may return `202 Accepted` immediately upon enqueuing a request, while the true outcome appears only after a consumer finishes. Measuring API status alone can leave the system looking "green" for hours while users go unserved.

```mermaid
sequenceDiagram
    participant U as User
    participant A as API
    participant Q as Queue
    participant W as Worker
    participant D as Database
    U->>A: Submit report export request
    A->>Q: Publish job
    A-->>U: 202 Accepted
    Q->>W: Deliver job
    W->>D: Read data / generate report
    alt Worker succeeds
        D-->>W: Complete data
        W->>D: Write result and mark complete
    else Worker fails or acks wrongly
        W-->>Q: Retry, DLQ, or ack without completing
    end
    Note over U,D: HTTP 202 does not prove the report completed on time
```

### 8.1. Essential Metrics

| Metric | Description | Key Watchouts |
| --- | --- | --- |
| **Accepted vs completed** | Accepted requests vs operations reaching a final result | Both figures must share the same cohort definition and aligned timeframe |
| **Completion within deadline** | Ratio of jobs completing within deadline | Count overdue pending jobs as failures; avoid counting only finished jobs |
| **Age of oldest pending** | Age of the oldest unfinished task | Low queue depth can still hide stuck jobs if wrongly acked |
| **Queue lag / retry / DLQ** | Backlog, retry attempts, messages moved to DLQ | Aids diagnosis; does not always represent user outcomes |
| **Result freshness** | Time from source update until data is usable | Crucial for reporting, ETL, and search |
| **Reconciliation / invariant** | Outcomes processed accurately without gaps/duplicates | Exposes silent correctness bugs invisible to HTTP metrics |

**Common mistake:** `accepted` and `completed` counters measured over the same 5-minute window do not necessarily match because jobs finish later or arrived in a prior window. To measure on-time completion accurately, track **each job by intake cohort and deadline** and emit final outcomes, or choose a measurement aligned with the business lifecycle.

### 8.2. Cases Requiring Special Investigation

- Consumers keep heartbeating while repeatedly processing the same job.
- One shard has no active consumer; total throughput still looks high thanks to other shards.
- Dead-letter queue grows slowly with no alert configured.
- Unbounded retries amplify latency and duplicate side effects.
- "At-least-once" delivery produces duplicates; non-idempotent handlers corrupt results.
- Result caches serve stale reports, so users see no errors.

Never bulk-replay payment jobs or financial transactions without understanding **idempotency, event ordering, and reconciliation state**. A hasty backlog fix can cause worse damage than the original bug.

## 9. When Should an Incident Be Activated?

**Severity reflects impact and risk, not whether a dashboard is red or green.** A partial failure hitting 2% of users can still be severe if those users are checking out, logging in, or accessing safety-critical data.

Assess systematically:

1. **Which critical journey is affected?** Is there a safe workaround?
2. **Scale:** count of users or operations, transaction share, specific region/tenant/provider, confidence of estimate.
3. **Failure mode:** total outage, slowness, wrong data, degraded fallback, or risk of lost/duplicate transactions.
4. **Trajectory:** when did it start, is it growing or shrinking, is it spreading to other cohorts?
5. **Risk:** correctness, irreversible harm, security, personal data, service obligations, blast radius.
6. **Coordination:** who is the service owner, on-call point of contact, affected partner, and communications lead?

| Situation | Preliminary Assessment | Notes |
| --- | --- | --- |
| 2% of requests are 100 ms slower, within experience limits, with spare capacity | Monitor and tune if no significant impact | Watch trend; avoid unnecessary pages |
| 2% of checkouts risk double charging | Escalate urgently per appropriate process | Small volume does not imply low risk |
| One region serves data hours out of date | Assess impact by data type, users, and freshness requirements | HTTP 200 does not mean data is valid |
| Only one auth partner is down, impacting a key enterprise customer | May require Incident Command depending on SLA and scope | Do not judge solely by global traffic share |
| Whole system switches to fallback without minor features, core SLO still met | May be an intentional brownout; monitor and communicate accordingly | Know whether fallback complies with commitments |

Specific `SEV1`/`SEV2` thresholds depend on organizational policy. Never infer severity solely from a percentage or an alert name. Suspected security, data-loss, or major-harm incidents must follow specialized paths where defined by policy.

## 10. Triage Workflow from Symptoms to Mitigation

```mermaid
flowchart TD
    A[Local SLI Drop / Synthetic Fail / User Report] --> B[Is Monitoring Data Trustworthy?]
    B -- Missing or Delayed --> C[Verify Probe / Collector and Use Independent Sources]
    B -- Yes --> D[Identify Time, Journey, and Affected Cohort]
    C --> D
    D --> E[Compare Failing Cohort vs Healthy Cohort]
    E --> F[Check Deploys, Flags, Regions, Providers, Shards]
    F --> G[Logs / Traces / Business Events]
    G --> H[Hypotheses and Mitigation]
    H --> I[Re-measure SLI and Synthetics by Cohort]
    I --> J{Business Outcomes and Backlog Healthy?}
    J -- No --> E
    J -- Yes --> K[Communicate, Verify Recovery, Postmortem]
```

### 10.1. First 15-Minute Checklist

> 15 minutes is an **illustrative drill timeframe**, not a universal response SLA; high-risk indicators require immediate action per policy.

1. **Capture the symptom:** what fails, who is affected, who first reported it, observation timestamp, and confidence level.
2. **Verify measurement reliability:** do metrics have fresh samples, are probes running, are client events blocked, is data delayed?
3. **Slice by impact dimensions:** route, region, provider, app version, tenant group, worker shard, feature flag.
4. **Compare against healthy cohorts:** compare the same journey and timeframe; differences are clues, not yet proof of cause.
5. **Inspect change timeline:** deploys, configs, flags, client releases, DNS, certificates, dependency versions, scheduled jobs.
6. **Open relevant traces/logs:** sample from the failing cohort; inspect timeouts, retries, fallbacks, stale reads, dead letters, and causes of wrong state.
7. **Estimate impact and decide coordination:** service owner/on-call logs findings, opens an incident or assigns monitored ownership; do not wait for proven root cause if risk is significant.
8. **Propose safe mitigation:** rollback, limit rollout, shift traffic, failover, disable failing feature, drain backlog safely.
9. **Define closure criteria upfront:** cohort SLI, synthetic journey, accurate/fresh data, and backlogged work drained.

A powerful triage technique is **control comparison**: compare failing and succeeding requests in the same timeframe across versions/regions/providers; avoid blaming a recent deploy without supporting evidence.

### 10.2. What to Avoid During Response

- **Do not add unbounded retries** when a dependency is overloaded: retries multiply traffic and spread failures.
- **Do not shift all traffic to remaining regions** without checking capacity, data sync, and burst tolerance.
- **Do not carelessly roll back data schemas** if older code is incompatible with newer data.
- **Do not purge queues or DLQs just to turn dashboards green**; preserve and process important transactions per runbook.
- **Do not declare recovery after one passing synthetic** or because CPU dropped; check affected cohorts and business outcomes.
- **Do not share traces/logs containing PII, tokens, or payment data** in shared incident channels.

## 11. Case Study: One Payment Method Silently Fails

### 11.1. Hypothetical Context

The checkout service supports providers A and B. Provider B handles 2% of traffic; after a callback configuration change, part of B's transactions stay pending even though the gateway returned HTTP 202. All pods are healthy. Existing alerts watch HTTP 5xx, CPU, and ingress request latency.

All timestamps, metrics, and cohort names here are **hypothetical learning data**.

| Time | Observed Data | Interpretation and Action |
| --- | --- | --- |
| **09:00** | Global checkout SLI 99.95%; both providers normal | Pre-change baseline |
| **09:05** | Provider B callback config deployed | Log change marker; do not assume failure yet |
| **09:10** | HTTP 5xx still ~0.1%; CPU 35%; provider B completion drops to 65% | A per-provider SLI detects this directly |
| **09:13** | Support receives reports: "charged, order pending" | Adds user-outcome signal |
| **09:15** | Provider B synthetic fails to receive timely confirmation; overall queue depth unchanged | Confirms local journey bug, points to consumer/callback |
| **09:18** | Logs show `callback_signature_rejected`; traces show API intake without post-callback completion event | Formulate hypothesis and activate impact-based coordination |
| **09:25** | Restore compatible config, constrain retries and idempotency | Mitigate, monitor for duplicate transactions |
| **09:40** | Provider B SLI returns toward acceptable threshold, probes pass; pending transactions remain | Do not close incident yet; continue backlog reconciliation |
| **10:05** | Backlogged transactions verified and processed per reconciliation table | Confirm business recovery, update users/partners |

### 11.2. How One Aggregate Metric Hides the Problem

If 10 minutes contain 98,000 checkouts via A at 100% success and 2,000 checkouts via B at 65% success, the global rate is:

\[
\frac{98\,000 + 0.65 \times 2\,000}{100\,000} = 99.3\%
\]

The global 99.3% figure is still a meaningful drop against a 99.9% SLO, yet it **obscures the cause and affected cohort**. On dashboards with coarse thresholds or noisy baselines, a fault affecting a small traffic slice might not trigger the right alert path; nevertheless, 700 transactions via B failed. The per-provider ratio is 65%, making severity obvious for that cohort.

### 11.3. Connecting to Incident Command

- **Detection:** alert on provider B completion rate, or support/synthetic confirmation.
- **Severity:** assessed from transaction count, potential loss, double-charge risk, pending duration, and risk of spreading to provider A.
- **Incident Commander:** assigns checkout engineer, reconciliation owner, and support/partner liaison; sets update cadence.
- **Investigation:** segmented metrics, config changes, signature logs, callback traces, and final states.
- **Mitigation:** restore config, block unsafe retries, reconcile transactions, verify zero double charges.
- **Communication:** state the confirmed affected function and cohort, advise users not to retry payment if status is unclear; do not claim root cause before proof.
- **Recovery:** sustained SLI and synthetic recovery **plus** pending transactions processed and reconciled.
- **Postmortem:** review why HTTP metrics missed business outcomes, who has permission to change callback configs, how to drill provider-B faults, and assign owners to fix dashboards/runbooks.

## 12. Misreading Signals: Common Traps

| Trap | Wrong Conclusion Likely | Better Verification |
| --- | --- | --- |
| **Looking only at total traffic** | "99% success means we are fine" | Segment critical cohorts, failed operation counts, and business nature |
| **Low average latency** | "All users are fast" | Exceedance ratio, tail latency, client timeouts |
| **HTTP 200/202** | "Transaction completed" | Measure final state, correctness, freshness, deadlines |
| **Pod Ready / normal CPU** | "Service is healthy" | Check user SLIs and per-flow dependencies |
| **Queue depth equals 0** | "No backlog" | Check oldest pending job age, DLQ, erroneous acks, and reconciliation |
| **No errors in logs** | "No failures occurred" | Check log ingestion, coverage, and business logic that emits no exceptions |
| **One passing synthetic** | "All regions and platforms are fine" | Multi-region, cross-device/version probes and RUM |
| **Canary at only 1% traffic** | "Too small to worry about" | If bug harms correctness or irreversible transactions, act on risk |
| **CPU drops after rollback** | "Incident is over" | Monitor cohort SLI, backlog, wrong data, and residual impact |
| **High error rate at tiny traffic** | "Definitely a major outage" | Check sample size, failed count, independent evidence, and criticality |
| **Zero error rate with zero requests** | "SLO is met" | Distinguish no traffic, lost instrumentation, and genuine success |
| **Low error rate because users stopped retrying** | "Incident resolved itself" | Inspect conversion, journey starts, user reports, and synthetics |

## 13. Runbook for Detecting Partial Failures

Adapt the template below to each service, linking real dashboards, owners, and safe mitigations.

```text
RUNBOOK: suspected partial failure / silent degradation

TRIGGER
- Cohort SLI below threshold or abnormal burn rate spike
- Synthetic E2E fails at a vantage point/region
- Deviation in business outcome/freshness/fallback
- Support/partner reports symptom with evidence

VERIFY
1. Is telemetry still emitting? Over what timeframe and denominator?
2. Which journey is failing, cohort, start time, affected operation count?
3. Cross-check client/RUM, synthetics, domain outcomes.
4. Compare failing cohort against healthy cohorts.
5. Open traces/logs and recent change timeline around onset.

ESCALATE
- Assess impact, data/transaction/safety risks, and blast radius.
- Notify on-call/Incident Commander per severity process.
- Assign technical owner and communications lead.

MITIGATE
- Verified rollback / rollout halt / traffic shift option.
- Control retries, idempotency, queues, reconciliation.
- Log actions, timestamps, actors, and evidence.

RECOVER
- Cohort SLI back to acceptable level over a representative window.
- Synthetics pass failing journey across affected regions/cohorts.
- Data accurate and fresh; backlogs, pending jobs, stuck transactions
  processed or under explicit tracking.
- Support/partners confirm no significant new symptoms.
- Update status and close incident per coordination decision.

AFTERWARD
- Write blameless postmortem; update SLIs, alerts, runbooks.
- Assign action items with owners, due dates, and acceptance criteria.
- Drill partial failure and telemetry-loss scenarios.
```

**Communication:** when only one cohort is affected, notices should describe the **confirmed affected group and feature** instead of calling the whole system "down." However, avoid claiming "only group X is affected" while scope is still under investigation. Share the next update time, verified workarounds, and any unresolved residual effects.

## 14. Hands-On Exercise: Detecting a Single-Region Reporting Bug

### 14.1. Prompt

A reporting system operates in 3 regions. Every 5 minutes, a pipeline ingests new records and updates reports. After a consumer routing change, data in `region-c` lags by 50 minutes, while `region-a` and `region-b` stay fresh. The API returns 200, global p95 latency is 120 ms, average CPU is 25%, and global queue depth is low. One enterprise customer in `region-c` reports: "today's report is missing transactions."

Assumptions:

| Region | Active Users | Latest Data Age | API 5xx | HTTP-200-Only Synthetic |
| --- | ---: | ---: | ---: | --- |
| region-a | 15,000 | 2 minutes | 0.1% | Pass |
| region-b | 20,000 | 3 minutes | 0.1% | Pass |
| region-c | 500 | **50 minutes** | 0.1% | Pass |

**Tasks:**

1. Explain why current metrics and synthetics failed to report an error.
2. Define one freshness SLI, one completeness SLI, and a business-outcome check for reporting.
3. Choose segmentation labels to detect `region-c` while keeping cardinality reasonable.
4. Design actionable alerts; describe how to verify the issue is isolated to that region and how to detect missing telemetry.
5. List five triage actions, specifying evidence needed before choosing rollback, failover, or data replay.
6. Propose incident closure conditions, a status update message, and at least two postmortem action items.

### 14.2. Suggested Solution

- **Why missed:** API still returns 200 with stale data, CPU/HTTP metrics do not measure freshness, and synthetics check protocol status only. Aggregate latency stays low because caches answer quickly.
- **Freshness SLI:** ratio of updates per region whose data arrives on time within 5 minutes of source (or age of latest data stays below threshold if continuously updated). Distinguish when source had data from when the report displayed it.
- **Completeness SLI:** ratio of expected records/batches appearing accurately in reports per source watermark/cohort; reconcile record counts, total amounts, and business keys rather than just counting completed jobs.
- **Segmentation:** `pipeline`, `region`, `result`, without adding transaction IDs as metric labels. Keep separate drill-down dashboards for batches/accounts when needed.
- **Alerts:** `region-c` freshness > threshold across multiple cycles or SLI breach; paired with missing-metric/exporter health checks. Synthetics must verify timestamps or known fixtures instead of status codes alone.
- **Triage:** inspect routing change timestamps, `region-c` consumer assignments, queue lag/DLQ, watermarks and reconciliation output, batch processing logs/traces; compare `region-a/b` as control groups.
- **Mitigation:** consider rollback or consumer rebalancing after checking state and non-duplicate replay safety; never replay blindly.
- **Recovery:** `region-c` data catches up to source, completeness checks pass, freshness synthetics pass, and customer reports reflect accurate records; monitor for at least enough update cycles per runbook.
- **Postmortem:** add per-region freshness SLIs, content-verifying synthetics, assignment/shard monitoring, idempotent replay runbooks, and stale-data drills.

### 14.3. Practical Deployment Checklist

- [ ] Journeys and user cohorts that can fail independently are cataloged.
- [ ] Every journey has an SLI measuring **final outcomes**, not just HTTP/pod health.
- [ ] Dashboards and alerts exist by region, version, provider, or business-critical cohort.
- [ ] Sample counts, absent/no-traffic handling, and telemetry-health checks are implemented.
- [ ] Tail latency, fallback/retry, freshness, correctness, and completion signals are covered where needed.
- [ ] Multi-vantage synthetics or RUM are sufficient to isolate single-client/region failures.
- [ ] Clear links connect metrics → logs/traces → deployment changes → business outcomes.
- [ ] Runbooks define who decides incident severity, safe mitigation criteria, recovery proof, and communications.
- [ ] Drills have been run for single-shard/provider failures, stale data, and false-green global dashboards.

## 15. Key Takeaways

**Partial failures and silent degradation happen where aggregated measurements do not look.** A service can return 200, pods stay `Ready`, CPU stay calm, and simple synthetics keep passing while a user group cannot finish tasks, sees stale data, or gets wrong results. To detect reliably, measure **outcomes from the user's side**, segment along boundaries that can fail independently, verify data freshness and telemetry reliability, use logs/traces to isolate causes, and confirm recovery only when **every affected cohort** has returned to acceptable quality and backlogged side effects are cleared.
