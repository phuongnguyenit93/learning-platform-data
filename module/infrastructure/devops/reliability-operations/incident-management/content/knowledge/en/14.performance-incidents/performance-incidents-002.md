# Analyzing Latency by Percentiles and User Cohorts

The checkout dashboard shows **system-wide p95 at only 180 ms**, well below the 400 ms alert threshold. Yet customers paying by card in one region are waiting **2.5 seconds** per action. Aggregated across all requests, this cohort makes up only a few percent of traffic and disappears from the overall p95 picture. If the Incident Commander (IC) declares the service healthy solely because the aggregate chart is green, the organization can miss an incident severely degrading a specific user group.

To avoid that mistake, you must **read latency distributions** rather than a single average, while **segmenting by meaningful user cohorts and business journeys**. This analysis must be paired with sample counts, failure rates, timeouts, and actual transaction outcomes.

This lesson belongs to the **Performance Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The concepts sit within the full incident management lifecycle: detection, impact verification, severity classification, Incident Command, investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvements, and response drills.

**After this lesson, you will be able to:**

1. Accurately explain **p50, p90, p95, and p99**, measurement points, and the sample sets used to calculate them.
2. Compute simple percentiles, spot **tail latency**, and identify cases where aggregate p95 hides small user groups.
3. Choose segmentation dimensions by region, tenant, device, version, transaction type, or payment method without creating high-cardinality labels.
4. Distinguish genuine performance changes from **traffic mix shifts**, small samples, missing telemetry, and timed-out requests omitted from histograms.
5. Write reference queries/dashboard layouts, triage incidents by cohort, and confirm recovery only after verifying **every previously affected group**.

## 1. What Do Latency and Percentiles Answer?

**Latency** is the elapsed time from a defined start point to a defined end point for a request or operation. For checkout, for example, it may be measured from when the client sends the request until it receives a response, or from when the gateway receives the HTTP request until it returns the response. Those two intervals are **not always identical**.

When measuring many requests, a single average fails to represent the distribution. For example, 99 transactions take 100 ms while one takes 10 seconds: most customers see fast responses, while anyone hitting the slow request may consider the service unusable.

**Percentiles (quantiles)** describe thresholds within an observed data distribution:

| Percentile | Standard Reading | What It Reveals |
|---|---|---|
| **p50 / median** | Roughly 50% of samples have latency at or below p50. | Typical experience in the middle of the distribution. |
| **p90** | Roughly 90% of samples are at or below p90. | Requests slower than the common baseline. |
| **p95** | Roughly 95% of samples are at or below p95. | Slow tail, often useful for monitoring interactive services. |
| **p99** | Roughly 99% of samples are at or below p99. | Very slow group; sensitive to stalls, timeouts, and small samples. |
| **Maximum** | Largest observed duration. | Extreme outliers; noisy and dependent on sample size. |

If **p95 = 800 ms**, the accurate reading is *the 95th percentile threshold in the measured sample is approximately 800 ms*. It does **not** mean the slowest requests take 800 ms; the remaining 5% can be much slower. Nor does it directly mean “95% of users are happy,” since one user can generate multiple requests and responses may still be errors.

### Percentiles Are Not Success Rates

Percentiles summarize **time**, whereas success rates summarize **outcomes**. A service returning 503 in 15 ms can show an extremely low p95 alongside a high error rate. Conversely, a service with slow p95 that eventually succeeds can still cause impact if users abandon operations or miss deadlines.

Therefore, during an incident, measure at least:

- **Duration** of requests/transactions, explicitly noting client vs server and success vs all outcomes.
- **Outcomes**: success, failure, timeout, cancellation, or pending.
- **Sample counts** and valid users/transactions per cohort.
- **Business deadlines**: a transaction succeeding after 30 seconds may no longer be useful if the goal is a response under 3 seconds.

## 2. Computing Percentiles from Raw Data

Given a set of latency values, first sort the observations from smallest to largest. One simple method is **nearest rank**:

\[
r=\lceil p\times n\rceil
\]

Where \(p\) ranges from 0 to 1, \(n\) is sample count, and \(r\) is the 1-based position in the sorted sequence. The value at position \(r\) is taken as the percentile. This is **one convention**; statistical libraries may interpolate differently, so results on small datasets may vary slightly.

### Worked Example with 20 Requests

Suppose 20 completed requests have these latencies:

| Sorted Position | Sample Count | Latency |
|---|---:|---:|
| 1–10 | 10 | 100 ms |
| 11–15 | 5 | 120 ms |
| 16–18 | 3 | 300 ms |
| 19 | 1 | 1,500 ms |
| 20 | 1 | 3,000 ms |

Using nearest rank:

~~~text
p50: ceil(0.50 × 20) = 10  → 100 ms
p90: ceil(0.90 × 20) = 18  → 300 ms
p95: ceil(0.95 × 20) = 19  → 1,500 ms
p99: ceil(0.99 × 20) = 20  → 3,000 ms
~~~

**p50 is only 100 ms while p95 is 1.5 seconds and p99 is 3 seconds.** Looking only at the median makes it very easy for on-call to overlook severely delayed operations.

However, **20 samples are too few** to reliably judge a distribution tail: p99 here is simply the single maximum sample. Adding just a few requests can shift p99 sharply. Always display **sample count, window length, and real usage frequency** alongside percentiles.

### Percentiles Cannot Be Added or Averaged Directly

- The p95 of pod A and the p95 of pod B **cannot be averaged** to obtain the system-wide p95.
- The p95 of 09:00–09:05 and 09:05–09:10 **cannot be averaged** to represent the full 10-minute p95.
- The p95 of two user cohorts with different request counts **cannot be simply averaged** to represent all requests or all users.

To compute an aggregate p95, you need **mergeable distributions or summaries**: raw observations, histograms with compatible buckets, or distribution sketches supporting merging with known error bounds.

## 3. System-Wide p95 Can Hide a User Cohort

Consider a window containing **10,000 successful requests** on the same checkout endpoint:

| Cohort | Request Count | Hypothetical Latency Distribution | User Experience |
|---|---:|---|---|
| **A — standard payments** | 9,500 (95%) | All at or below **200 ms**. | Snappy responses. |
| **B — card payments in region A** | 500 (5%) | All around **2,500 ms**. | Every operation in this group is visibly slow. |

By nearest rank, observation **9,500** out of 10,000 still sits inside cohort A. Consequently, **overall p95 does not exceed 200 ms**, even though **100% of cohort B requests take ~2.5 seconds**. Aggregate p99 may reflect cohort B since the slow tail represents 5% of requests, yet if the impacted group accounts for only 0.1%, **even aggregate p99 can miss it**.

Thus, a green global dashboard **never proves every service segment is healthy**.

~~~mermaid
flowchart LR
    R["10,000 checkout requests"] --> A["Cohort A: 9,500 requests<br/>≤ 200 ms"]
    R --> B["Cohort B: 500 requests<br/>≈ 2,500 ms"]
    A --> G["Overall p95 ≤ 200 ms"]
    B --> G
    B --> H["Cohort B p95 ≈ 2,500 ms"]
    G --> I["Global alert may not fire"]
    H --> J["Cohort-level alert/SLI needed"]
~~~

### Why Is This an Incident Management Problem?

Cohort B could be a key region, payment method, or enterprise tenant. While the IC looks at aggregate p95 and marks **RESOLVED**, every user in cohort B remains impacted. Beyond latency, this cohort may experience rising **checkout abandonment**, client-side timeouts, or heavy retries.

**Practical rule:** Check overall p95 for macro trends, but **always inspect previously impacted cohorts and core business journeys** before deciding severity or recovery.

## 4. Traffic Mix Shifts Can Make Aggregate Percentiles “Improve” Falsely

A subtler trap: **overall p95 drops even though every cohort got slower**. This is an aggregation effect caused by changing sample composition, analogous to Simpson's paradox in data analysis.

Suppose two cohorts each have uniform latency:

| Period | Fast Cohort A | Slow Cohort B | Aggregate p95 (nearest rank) |
|---|---|---|---:|
| **Before** | 900 requests at **100 ms** | 100 requests at **1,000 ms** | **1,000 ms** |
| **After** | 980 requests at **120 ms** | 20 requests at **1,100 ms** | **120 ms** |

In both cohorts, latency **got worse**: A moved from 100 → 120 ms; B moved from 1,000 → 1,100 ms. Yet because cohort B's share fell from 10% to 2%, observation 950 out of 1,000 in the second period falls inside cohort A. Aggregate p95 therefore plunges from 1,000 to 120 ms.

This is **not** proof that every cohort improved. Cohort B may have fewer requests because users abandoned the flow, upstream blocked requests, or customer mix shifted organically.

### How to Analyze Properly

1. Keep **identical cohort definitions, endpoints, measurement points, and success/error filters** across periods.
2. Compare **per-cohort p50/p95/p99**, alongside request counts and actual users/transactions.
3. Check whether **traffic shares** shifted across cohorts; investigate why the slow group lost samples.
4. If you need an aggregate view over a fixed composition, use **weighted/cohort-normalized analysis** with explicit assumptions; never present it as the live percentile of new traffic.
5. Check **unfinished requests** and error rates, because a cohort vanishing from a histogram can signal worsening failure rather than health.

**A strong investigation output** does not simply state “p95 dropped 88%,” but rather “aggregate p95 dropped because the slower transaction cohort shrank in share; per-cohort p95 worsened for both groups, and cohort B also lost valid transactions.”

## 5. Choosing User Cohorts/Segments by Impact Questions

Segmentation adds value when it answers **who is affected, why behavior differs, and where recovery must be verified**. Avoid creating unbounded labels just to generate more charts.

| Segmentation Dimension | Incident Question It Serves | Interpretation Risk |
|---|---|---|
| **Geography / region / zone** | Is one network area or regional dependency slow? | Client-reported region may differ from the backend region actually serving the request. |
| **Tenant / contract tier** | Is one key tenant or customer segment uniformly slow? | Raw tenant IDs can create high cardinality and sensitivity concerns. |
| **Device / OS / browser** | Are only older Android versions or Safari slow client-side? | Device mix, app versions, and networks often correlate. |
| **App version / release / flag** | Is a rollout or canary group affected? | User requests may cross multiple service versions. |
| **Network type** | Are 3G/4G mobile users slower than broadband users? | Network classification may be inaccurate or shift mid-session. |
| **User journey / endpoint** | Is checkout, login, or search slow? | One journey spans multiple requests and cannot be represented by a single endpoint. |
| **Payment method / operation type** | Which dependency slows down cards, e-wallets, or bank transfers? | Methods differ in frequency and business deadlines. |
| **Payload size / request class** | Are large orders or data exports unusually slow? | Larger payloads naturally carry higher latency; compare against matching baselines. |
| **New vs returning / rollout cohort** | Are new users hitting slowdowns during activation? | Define stable cohorts without putting PII into public metrics. |

### 5.1. Prioritize Business-Meaningful Segmentation

A good rule is to start from the **user journey** (checkout, login, order creation, receipt delivery), then add dimensions explaining differences (region, payment method, client version). For example:

> “Card checkout for Android users in region A has elevated p95” is far more actionable for investigation than “requests on pod-7 are slow,” because it directly describes user experience and opens comparisons across app version, network, and payment provider.

You do not need to track every combination of **region × tenant × device × route × version × payment method** as continuous time series. Combinatorial explosion drives huge observability costs and tiny noisy segments. Keep low-cardinality dimensions by default; drill down via authorized request logs or traces when needed.

### 5.2. Segment by Request or by User?

These two views differ:

- **Request-weighted p95:** 95% of **requests** in the sample are at or below threshold; heavy users contribute disproportionately.
- **Per-user experience:** each user or session gets an outcome, such as session checkout completion time or count of users exceeding the deadline.

Suppose 10 highly active users send 9,000 fast requests, while 100 other users each send 10 very slow requests. The request-weighted distribution looks far healthier than the distribution of **affected users**.

When assessing severity, estimate **affected users/valid transactions** if measurable, not just request counts. Use hashed/anonymized identifiers inside access-controlled analytics; **never place raw `user_id`, email, phone number, or payment tokens into metric labels**.

### 5.3. Keep Cohort Definitions Stable Across Comparisons

To compare pre- and post-mitigation, cohort definitions must stay consistent. A user routed to another region during failover shifts samples between two cohorts. Without recording routing/assignment at request time, on-call may assume region A recovered simply because all requests shifted to region B.

For percentage rollouts, ensure cohorts reflect the **feature flag at operation time**, rather than retroactively attributing all historical traffic to a user's current version.

## 6. Latency Must Be Measured on the Right Journey Segment

A request passes multiple milestones:

~~~text
Client initiates payment
    → DNS/TLS/network
    → API gateway receives request
    → waits in admission/queue
    → checkout app processes
    → calls payment provider
    → app returns HTTP response
    → client receives response
    → business outcome recorded/reconciled
~~~

### Common Latency Measurements

| Measurement | Start → End | Best at Detecting |
|---|---|---|
| **Client-perceived** | User starts → sees result or timeout. | Network, device, gateway, and overall UX. |
| **Server HTTP request** | Gateway/app receives → returns response. | Edge or backend delays, depending on instrumentation placement. |
| **Dependency span** | App calls DB/vendor → receives result/error. | Downstream components or connection pool waits. |
| **Queue waiting time** | Message enqueued → worker starts processing. | Backlog, concurrency limits, and admission congestion. |
| **Worker processing duration** | Worker starts → finishes job. | Whether execution itself is slow vs waiting in queue. |
| **Business completion time** | User requests → order/transaction completes properly. | Fast HTTP 200/202 masking slow asynchronous business processing. |

**Never subtract server p95 from client p95 to claim that is “network p95.”** The percentile of a difference **does not equal** the difference of two percentiles, and the underlying request sets may not even match. To decompose latency, use linked distributed tracing on the same requests or phase timings from compatible instrumentation.

### When App p95 Is Healthy Yet Users Wait

Possible causes include:

- Requests stall at CDN/gateway or over the network before reaching the app.
- Clients retry or execute multiple sequential API calls for one checkout.
- The app returns 202 Accepted quickly while the transaction completion queue lags.
- Older app versions misinterpret responses, causing UI stalls.
- The slowest requests time out or cancel and **disappear from success-only histograms**.

Cohorts must therefore be measured at **the point where the incident actually manifests**. If only server metrics exist, document that limitation explicitly.

## 7. How Timeouts, Errors, and “Missing Samples” Distort Percentiles

Many histograms record duration only when a request **completes**. If 100 requests start, 70 return quickly, and 30 remain pending or hit client-side timeouts unobserved by the server, p95 of the 70 responses stays very low.

This is **survivor bias**: the slowest requests are absent from the dataset on-call is reading.

### 7.1. Cases to Inspect

1. **Filtering only `outcome=success`:** 5xx responses and timeouts vanish from the histogram, keeping success p95 rosy even as availability collapses.
2. **In-flight requests:** not yet completed, so omitted from completion latency in the current window.
3. **Client cancellations before server reply:** apps may record cancellations differently or omit them; check RUM/edge/traces.
4. **Telemetry sampling:** low trace sampling rates can miss rare transactions; check sampling rules and collection methods.
5. **Coordinated omission in load tests:** load generators that pause sending new requests while waiting for prior replies hide wait times real traffic encounters; match generation and measurement to actual demand.
6. **Zero remaining traffic:** p95 is undefined or sample-starved; **never interpret as 0 ms or healthy**.

### 7.2. Combining Latency with Deadline Success

For a business flow, define a **good event**:

> “A valid logical checkout is confirmed successfully with accurate data and completes within 3 seconds of the user action.”

Then:

\[
\text{Good-event ratio}
=\frac{\text{logical checkouts meeting criteria}}{\text{eligible logical checkouts}}
\]

This metric combines **time and outcome**, avoiding green success-only p95 while many transactions never finish. The 3-second threshold is **illustrative** and must match actual SLOs and business expectations.

If an operation retries five times, define clearly whether that counts as **one logical operation** or five HTTP attempts so the denominator stays accurate. Alongside the ratio, track **timeouts, errors, cancellations, in-flight count, and backlog** per cohort.

## 8. Small Samples, Confidence, and Low-Traffic Cohorts

Monitoring p99 for a cohort receiving only 7 requests/hour creates noisy alerts. One unusually slow request makes tail percentiles jump wildly; zero requests make percentiles disappear.

| Data State | Valid Conclusion | Invalid Conclusion |
|---|---|---|
| **Large representative sample, healthy telemetry** | Percentiles show trends within that cohort. | Percentiles prove root cause or global health. |
| **Small sample** | A few requests show high/low latency; gather more signals. | p99 is “definitely spiking” or “back to normal.” |
| **No samples** | No latency data exists for the current window. | Service is healthy because p95 is blank/0. |
| **Success-only recording, timeouts rising** | Surviving successful requests completed at some latency. | The entire cohort has recovered. |
| **Sampling/pipeline drop** | Observability visibility is degraded. | No incident because dashboards aren't red. |

### Handling Small Cohorts

- Display **sample count** and **observation window** next to p95/p99.
- Combine with **synthetic transactions** covering key regions, routes, or payment methods.
- Track **absolute error counts**, deadline misses, customer reports, and business ledger data.
- Use longer windows or observe a **meaningful business cycle**, without letting this delay urgent action on severe data risks.
- When reporting “insufficient samples,” assign an owner to verify or trigger controlled active probes.
- Classify severity by **actual impact and risk**, never discarding an important customer cohort via a blanket min-samples cutoff.

**A single wrong balance update** can require urgent response even without 100 samples for a stable p95. Percentile stability rules and data-safety rules are not interchangeable.

## 9. Designing Cohort-Aware Observability Data

To support cohort analysis, each metric or event needs context on **measurement boundary, outcome, duration, cohort, and version**.

### 9.1. Example Event Schema for Offline Analysis

~~~yaml
event_id: req-9fc2
event_at: '2026-12-01T09:07:23+07:00'
service: checkout
route: /checkout
environment: production
region: region-a
payment_method: card
app_version_cohort: v2
device_class: mobile
duration_ms: 2560
latency_measurement: client_to_result
outcome: success
within_business_deadline: false
trace_reference: 'Access-controlled trace reference'
~~~

This is an **educational schema sample**; in production, event IDs and trace references must enforce access controls, and personally identifiable transaction details must not enter unprotected telemetry.

The `duration_ms` field is meaningful only when `latency_measurement` specifies start and end points. If instrumentation shifts from server-side to client-side in a deployment, a chart jump may not represent a real regression.

### 9.2. Metric Labels Should Have Bounded Cardinality

Example bounded labels for continuous histograms:

~~~text
service=checkout
route=/checkout
region=region-a
payment_method=card
app_version_cohort=v2
outcome=success
~~~

Keep **raw `user_id`, `order_id`, email, `session_id`, tokens, or `trace_id`** out of high-cardinality time-series labels. Tenant-specific investigation can use coarse tenant tiers, access-controlled log/trace queries, or dedicated analytics datasets depending on system architecture.

**Over-segmenting too many dimensions** leaves each cohort with too few requests, making percentiles noisy and straining monitoring infrastructure. Default dashboards to **journey + region**, enabling drill-down by payment method/version when signals diverge.

## 10. Computing Per-Cohort p95 in Prometheus: Reference Examples

Assume a system exposes **classic histogram** metrics in seconds:

- `http_request_duration_seconds_bucket` with labels `le`, `service`, `route`, `region`, `payment_method`, `outcome`.
- `http_request_duration_seconds_count` with the same labels except `le`.

These names are **hypothetical for illustrating PromQL**. Verify real instrumentation, buckets, labels, and semantics; queries cannot be pasted verbatim if schemas differ.

### 10.1. Successful-Request p95 by Region and Payment Method

~~~promql
histogram_quantile(
  0.95,
  sum by (le, region, payment_method) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout", route="/checkout", outcome="success"
      }[5m]
    )
  )
)
~~~

With classic histograms, you must **preserve the `le` label** when summing buckets. The function returns latency **in seconds** because the histogram is instrumented in seconds. Keeping `region` and `payment_method` outputs a separate p95 per cohort.

### 10.2. Overall p95 for the Same Endpoint

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout", route="/checkout", outcome="success"
      }[5m]
    )
  )
)
~~~

These two queries are **not semantically equivalent**. The second mixes cohorts and can obscure a slow, lower-volume group. Never substitute the aggregate query when deciding recovery for a known impacted cohort.

### 10.3. Counting Successful Samples per Cohort

~~~promql
sum by (region, payment_method) (
  increase(
    http_request_duration_seconds_count{
      service="checkout", route="/checkout", outcome="success"
    }[5m]
  )
)
~~~

Display **count** alongside p95. If a cohort has zero traffic, never treat “missing p95” as recovered. Here, counts cover only **recorded successful requests**. Maintain separate panels for failures, timeouts, cancellations, offered/accepted load, and logical checkout outcomes.

### 10.4. On-Time Deadline Ratio for Logical Operations

If a counter `checkout_logical_attempts_total` increments exactly **once per logical checkout reaching a final outcome**, labeled by `region`, `payment_method`, and `within_deadline`:

~~~promql
sum by (region, payment_method) (
  rate(checkout_logical_attempts_total{
    final_outcome="success", within_deadline="true"
  }[5m])
)
/
sum by (region, payment_method) (
  rate(checkout_logical_attempts_total[5m])
)
~~~

This query is valid **only when** the underlying counter matches that definition: all eligible final outcomes appear, HTTP retries are not counted as separate logical operations, and duration uses consistent start/end points. Zero denominators or missing data must render as **unknown/insufficient data**, never green.

### 10.5. Histogram Traps

1. **Bucket resolution:** `histogram_quantile` interpolates across bucket edges; sparse buckets around the SLO introduce noticeable p95 error.
2. **Units:** `duration_seconds` outputs seconds; convert consistently if displaying milliseconds.
3. **Bucket compatibility:** aggregate histograms only when bucket boundaries, units, and semantics match.
4. **Never average per-pod p95:** sum buckets first, then calculate the quantile.
5. **Never compare success-only p95 directly against all-request p95:** differing filters create non-comparable sample sets.
6. **Native histograms/sketches:** use different estimation and merging semantics; verify error bounds and syntax rather than blindly applying classic histogram formulas.
7. **Scrape gaps/resets:** dropped scrapes or counter resets skew sample counts; verify telemetry pipeline health.

## 11. Offline SQL Analysis for Deep Cohort Checks

When default dashboards lack a needed dimension during an incident, access-controlled request-event or RUM tables can help investigate. Example **PostgreSQL-style SQL**, assuming completed request data sits in `request_events`:

~~~sql
SELECT
    region,
    payment_method,
    COUNT(*) AS sample_count,
    PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY duration_ms) AS p50_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY duration_ms) AS p95_ms,
    PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY duration_ms) AS p99_ms
FROM request_events
WHERE service = 'checkout'
  AND route = '/checkout'
  AND outcome = 'success'
  AND completed_at >= TIMESTAMPTZ '2026-12-01 09:00:00+07'
  AND completed_at < TIMESTAMPTZ '2026-12-01 09:05:00+07'
GROUP BY region, payment_method
ORDER BY sample_count DESC;
~~~

`PERCENTILE_CONT` may **interpolate between observations**, so it will not always match the nearest-rank values in Section 2. Keep calculation methods consistent across comparisons and tools.

**Query limitations:** it inspects only **successful requests completed within the `completed_at` window**; it misses timeouts, in-flight requests, and transactions that never finish. Follow up by cross-checking **ingress events, client outcomes, cancellations, and business operation IDs**. Never mix client and server durations in the same distribution if their boundaries differ.

### Counting Affected Users Differs from Counting Requests

Where authorized to query protected identifiers, compute **sessions/users exceeding deadlines** or **logical checkout failure rate per cohort**. This requires dedicated deduplication and privacy controls and cannot be inferred from `COUNT(*)` on an HTTP request table.

## 12. Designing Dashboards to Detect Cohort Incidents

An Incident Command dashboard should pair **an aggregate view, critical cohorts, and drill-down capability**:

| Dashboard Panel | Displays | Purpose |
|---|---|---|
| **User journey overview** | Good-event ratio, client/server p50/p95/p99, errors/timeouts, offered/completed/goodput. | Understand overall user experience. |
| **Cohort heatmap** | Region × payment method or route × version, showing p95 alongside sample count. | Catch slow cohorts even when totals stay green. |
| **Traffic mix** | Request shares, logical transactions, and user counts per cohort over time. | Detect aggregate shifts caused by traffic composition. |
| **Outcome breakdown** | Success, server error, client timeout, 429, cancel, unfinished. | Avoid survivor bias in success-only histograms. |
| **Tail diagnostics** | p99, histogram, deadline-miss count, trace exemplars. | Pinpoint tail slowness and technical origins. |
| **Dependency/queue** | Payment timeouts, DB pool wait, oldest message age, retries, backlog. | Isolate slowness sources and downstream consequences. |
| **Change markers** | Deploys, flags, routing, versions, traffic shifts. | Correlate timestamps without assuming causality. |
| **Monitoring coverage** | Active cohorts with data, empty cohorts, synthetic status. | Prevent mistaking missing telemetry for health. |

### Set Thresholds by Journey SLO, Not Arbitrary Numbers

An illustrative SLO might be: **99% of logical checkouts in each critical cohort complete accurately within 3 seconds over the agreed evaluation period**. You then track the **good-event ratio** and alert on error-budget burn rate or business deadlines, rather than relying solely on a global p95 threshold.

**This is a design example**, not a universal standard. Batch jobs, search, and financial settlement carry different latency, volume, and risk profiles.

### Alerting on Cohorts Without Triggering Alert Storms

- Prioritize **critical business journeys and sufficiently representative segments**.
- Use **dual windows** to distinguish sudden drops from sustained burns, with immediate bypasses for data-integrity risks.
- Include **sample count and traffic volume** in alert context/conditions, never p99 alone.
- Maintain separate alerts for **telemetry loss or unexpected zero-traffic gaps**.
- Group latency alerts belonging to the same impact wave into **one incident** when evidence supports it, rather than paging separate incidents per cohort.
- Preserve authority to **escalate when a new cohort or severe risk** emerges, even when duplicate notifications are deduplicated.

## 13. Triage Workflow for a Cohort p95 Alert

When an alert such as “checkout-card-region-a high p95” fires, on-call should proceed in order:

1. **Identify the cohort:** which region, user journey, payment method, and version; is it production?
2. **Check samples:** request count, logical checkouts, success/failure counts, observation duration, telemetry health.
3. **Inspect the broader picture:** overall and per-cohort p50/p95/p99, errors/timeouts, deadline misses, goodput, traffic share.
4. **Confirm user impact:** synthetic checkout, customer reports, slow sessions, incomplete transactions.
5. **Compare same cohort before/after:** did traffic mix or routing changes fabricate an aggregate shift?
6. **Isolate the bottleneck:** client, gateway, application, payment dependency, queue, or business outcome.
7. **Review recent changes:** feature flags, deploys, routing, timeout/retry configs; record hypotheses with confidence levels.
8. **Classify severity and declare if thresholds are met:** impact on a small group can still be severe based on business value or risk.
9. **Organize Incident Command, mitigate safely:** specify owner, scope, reversal path, success metrics, and next check.
10. **Verify every previously failing cohort before Resolved**, never just the aggregate chart.

### Quick Diagnostic Table by Data Pattern

| Observation | Hypothesis to Test | Additional Evidence Needed |
|---|---|---|
| Global p95 normal, one cohort p95 spikes. | Cohort-specific dependency, route, or version issue. | Traffic mix, cohort counts, segmented traces, synthetics. |
| All cohort p95s rise after a deploy. | Shared code change or global bottleneck. | Traces, pool/queue metrics, change audit, offered load. |
| Success p95 drops while timeouts spike. | Fail-fast behavior or slow requests leaving sample. | Client/edge outcomes, in-flight, deadline misses. |
| p99 spikes with n=8. | A few outliers or tiny sample size. | Raw distribution, longer window, synthetics, error rate. |
| Global p95 falls while cohorts A & B both worsen. | Traffic share shifted between cohorts. | Sample counts, routing logs, cohort assignment. |
| App p95 low, client p95 high. | Network, gateway, client code, or multi-retry flows. | End-to-end request traces, RUM, edge latency, attempts per operation. |
| Cohort drops to zero requests after rollout. | Traffic blocked or telemetry broken. | Client ingress, routing rules, synthetics, rejections. |

### What Should the Live Incident Log Capture?

~~~text
09:06 DETECTION — checkout/card/region-a p95 elevated
Source: cohort dashboard; 520 success samples / 5 min
Cohort p95 ≈ 2.5 s, overall p95 ≈ 180 ms
Unknown: whether latency is client-side or at payment provider

09:09 IMPACT — region-a card synthetics slow, checkout abandonment rising
Most other cohorts normal; verifying region B

09:12 DECLARED — IC assumes command; provisional severity per impact policy
Checkout TL inspecting routing/traces, payment SME checking dependency
Comms update at 09:17, next at 09:30
~~~

Timestamps above are abbreviated for readability. Production logs should record **date, time, timezone, actor, source, confidence level, and next action**. Never write “root cause identified” merely because a trace and deployment share a timestamp.

## 14. Case Study: Overall p95 Green While Region A Card Payments Lag

**Hypothetical scenario:** Checkout has two payment routes; a feature flag shifts region A card payments to payment routing v2. The system instruments RUM/client latency, app histograms, gateway logs, and end-to-end transaction checks. All numbers and times below are purely instructional.

### 14.1. Data at Detection Time

In a window with 10,000 successful checkout requests:

- **9,500 requests** from other cohorts complete within **200 ms or less**.
- **500 requests** from **card/region-a/routing-v2** take roughly **2,500 ms**.
- **Overall successful-request p95 ≤ 200 ms**.
- **Cohort p95 for card/region-a/routing-v2 ≈ 2,500 ms**.
- Some users begin abandoning checkout due to long waits; therefore inspect **client timeouts, good-event ratio, and logical transactions**. Those rates cannot be deduced from the 10,000 successful requests alone.

**Key takeaway:** Alerting only on overall p95 is insufficient, and a **successful-request** chart fails to capture users who never finish.

### 14.2. Response Timeline

| Time (UTC+07:00) | Observation / Decision | Evidence & Accountability |
|---|---|---|
| **09:00** | Enabled routing v2 for limited rollout on card/region-a. | Change marker; **does not prove causality on its own**. |
| **09:02** | Client-perceived latency for this cohort begins rising visibly. | **Estimated** impact start from RUM and traces. |
| **09:06** | Cohort p95 and synthetic checkout alerts fire; overall p95 stays green. | On-call detects, verifies sample count and outcomes. |
| **09:09** | Team confirms most cohort B requests are slow and abandonment is rising. | Cohort impact assessed; not downplayed for being only 5% of total traffic. |
| **09:12** | IC declares provisional SEV2 per hypothetical policy, opens bridge, assigns roles. | IC, Technical Lead, payment SME, Comms, Scribe. |
| **09:16** | Traces show spans waiting on payment route v2; control cohort on v1 is unaffected. | Evidence supports **routing involvement**, final mechanism still open. |
| **09:20** | IC approves rolling back flag for card/region-a; verifies in-flight safety. | Clear mitigation owner and evaluation criteria. |
| **09:24** | Cohort p95 drops from ~2,500 to ~250 ms; timeouts/abandonment fall, queues stabilize. | Action effective; still requires E2E and data verification. |
| **09:30** | Previously failing cohorts pass E2E with sufficient traffic/telemetry coverage; IC enters Monitoring. | Illustrative 20-minute stability window; watcher assigned. |
| **09:40** | Cohort dashboards, client timeouts, and reconciliation remain within bounds. | Monitoring continues; not yet Resolved. |
| **09:50** | Continuous stability window met; verified region A cards and other methods have no secondary errors. | IC logs recovered timestamp, source, and scope. |
| **09:55** | Recovery announcement sent. | Notification time distinct from `recovered_at`. |
| **10:05** | Coordination closed; postmortem and route v2 testing assigned. | Closed; action items continue tracking. |

### 14.3. Key Decisions Explained

**At 09:09:** Do not dismiss the incident because global p95 is green. For the impacted cohort, p95 is ~2.5 seconds and checkout harm is real; severity depends on **cohort impact and risk**, not raw traffic share.

**At 09:16:** Temporal alignment between the routing flag and latency jump strengthens correlation when backed by traces/canaries, yet deeper root causes (connection pools, retry policies, or dependency timeouts) still need verification.

**At 09:24:** Falling p95 after rollback is encouraging, yet does not prove client timeouts, backlog, and transaction data are fully resolved. Run end-to-end checks before entering Monitoring/Resolved.

**At 09:50:** Recovery proof must cover **the exact cohort that failed**. If post-rollback card traffic stopped flowing through region A, missing samples on region A's dashboard do not equal recovery; verify the fallback route and business outcomes for those customers.

### 14.4. Timestamps and Recording Conventions

Under these hypothetical figures:

- Impact started 09:02; detected 09:06 → **4-minute detection delay**.
- Declared 09:12 → **6 minutes from detection to declaration**.
- Rollback started 09:20; improvement observed 09:24 → distinction between **action time** and **mitigation effect**.
- Monitoring 09:30–09:50 → **20-minute** illustrative observation window.
- Impact start to recovered 09:02–09:50 → **48 minutes** per scenario convention.

These measure **one incident**, not average MTTD/MTTR metrics. If later investigation shows client traces degraded earlier, record an **audited correction event** rather than overwriting earlier live-log entries.

## 15. Delegation and Mitigation by Affected Cohort

A single incident can span client/RUM, checkout, payment, observability, and data teams. The **IC** coordinates recovery objectives, while Technical Leads and SMEs own technical hypotheses and measurements.

| Role | Required Outputs |
|---|---|
| **Incident Commander** | Cohort scope, impact-based severity, update cadence, mitigation/Monitoring/Resolved decisions. |
| **Checkout Technical Lead** | Before/after traces and metrics, rollback plan, user-journey verification, technical recovery evidence. |
| **Payment/Dependency SME** | Explanation of routing v2 wait times/error conditions, timeout/retry/reconciliation risks. |
| **Client/RUM or observability owner** | Sample coverage, client timeouts, cohort dashboards, histogram and label accuracy. |
| **Data/business owner** | Confirmation of logical checkouts, duplicate checks, reconciliation, real outcomes. |
| **Communications Lead** | Targeted messaging for affected groups, scope-change updates, next update time. |
| **Scribe** | Live log: timestamps, actors, evidence, hypotheses, decisions, outcomes, handoffs. |

### Selecting Scope-Aligned Mitigations

| Mitigation | When Helpful | Risks to Verify |
|---|---|---|
| **Roll back flag only for impacted cohort** | New change affects mainly card/region-a. | Fallback route capacity, in-flight handling, idempotency. |
| **Shift traffic to healthy dependency** | One payment provider/region is slow. | Cross-route database/session/reconciliation mismatches. |
| **Cap retries / add backoff** | Cohort retries saturate dependency. | Fewer attempts may raise errors if deadlines/retryability mismatch. |
| **Adjust timeouts within total budget** | Evidence supports fairer wait limits and graceful failure. | Lengthening timeouts keeps more requests waiting and worsens saturation. |
| **Adjust capacity/concurrency** | Bottleneck confirmed at a scalable tier. | Downstream may become the next bottleneck or overload further. |
| **Temporarily shed non-essential features** | Protects priority checkout flow. | A subset of users loses features; communicate impact transparently. |

Never optimize one cohort's percentile by **dumping load onto another cohort** and calling the incident fixed. After any cohort-level intervention, inspect **both the target cohort and any cohort receiving shifted traffic**.

## 16. Criteria for Monitoring and Resolved

### Suggested Entry Criteria for Monitoring

- p95/p99 or deadline-miss rate for the **affected cohort** has returned within SLO bounds.
- Client timeouts, HTTP failures, cancellations, and logical checkout outcomes verified—not just success-only latency.
- Traffic and sample coverage are trustworthy **or valid active probes verified** low-volume cohorts.
- Backlog, retries, circuit breakers, and stuck/duplicate transaction risks are controlled.
- **Monitoring owner, stability window, metrics, update times, and recurrence triggers** are defined.

### Cohort-Aware Recovery Guards

| Check | Required Before Resolved |
|---|---|
| **Cohort coverage** | All previously affected cohorts measured or actively verified; missing data explained and handled. |
| **Latency tail** | Key-flow p95/tail within thresholds using identical measurement points and sufficient data. |
| **Business outcome** | Logical checkouts succeed on time, not just HTTP 200. |
| **Errors/timeouts** | Error/timeout/cancel rates and counts classified; unfinished requests not hidden. |
| **Queue and data** | Backlog/dead-letter/reconciliation meet policy; no severe ongoing impact. |
| **Traffic shift** | Old cohort did not vanish purely due to rerouting; receiving cohort is healthy. |
| **Stability** | Continuous window or meaningful business cycle completed per runbook. |
| **Approval** | Technical Lead, data/business owner if needed, and IC sign off with evidence. |

If faults recur during Monitoring, return to responding and **restart the stability window if policy requires continuous stability**. Never stitch together minutes on either side of a recurrence to claim “20 minutes passed.”

If a cohort handles only a few transactions per hour, 20 idle minutes prove **nothing**; run valid controlled synthetics or observe across a representative cycle depending on risk.

## 17. Communicating When Only One Cohort Is Slow

Messaging should specify **which group is affected, which action is slow, what is underway, and when the next update arrives**, rather than declaring “platform-wide outage” or “all systems normal” based solely on aggregates.

### Initial Update Template

> **09:14 — Investigating.** We are observing slower-than-normal card payment responses in region A, which may prevent some users from completing checkout within expected timeframes. Other payment methods are not currently showing the same degradation. Engineering is investigating cause and scope; next update at 09:30.

### Mitigation Update Template

> **09:25 — Mitigating.** We adjusted payment routing for the affected user group. Initial measurements show improved response times for this cohort; the team continues checking pending transactions, timeouts, and related data. Next update at 09:40.

### Monitoring Update Template

> **09:32 — Monitoring.** Card payments in region A are completing faster and more steadily. We continue verifying payment methods, app versions, remaining tasks, and overall stability before confirming full recovery.

### Recovery Update Template

> **09:55 — Resolved.** We verified at 09:50 that card payment flows in region A returned to stable operation, including end-to-end transaction and processing checks. Engineering is continuing to analyze the degradation mechanism and add safeguards.

**Never expose tenant codes, customer IDs, or sensitive dependency hypotheses** on public status pages. If impact shifts or widens, the Communications Lead must update messaging to reflect fresh data rather than leaving stale copy up just because global p95 stays green.

## 18. Blameless Postmortem for Cohort p95 Incidents

The postmortem must explain **why global alerts missed cohort B's experience**, why cohort B degraded, and what organizational changes accelerate detection and recovery.

### Questions to Answer

1. **True scope:** how many logical checkouts, users, or sessions were affected? Was any group hidden in aggregates?
2. **Measurement boundary:** was p95 client, gateway, or app? Did histograms capture success-only vs timeouts and unfinished requests?
3. **Traffic mix:** did cohort B's share change before/after due to routing, demand, or abandonment?
4. **Observability coverage:** why did the cohort alert fire at 09:06 while the global alert stayed silent? Did any critical group lack synthetics?
5. **Technical mechanism:** which routing, retry, dependency timeout, network, or client-version factors caused the slowdown?
6. **Mitigation decisions:** what did the team know at rollback time; what traffic-shift or data risks existed?
7. **Secondary impacts:** were there stuck transactions, retries, duplicates, backlog, or slowdowns in cohorts receiving shifted traffic?
8. **Recovery criteria:** why were Monitoring/Resolved approved; were per-cohort sample counts and windows adequate?
9. **Communication:** did updates reflect accurate scope or overbroad “system healthy” claims?
10. **Improvements:** which dashboards, SLIs, runbooks, rollout tests, and alerts need assigned owners?

Base analysis on evidence **available at response time**; avoid hindsight claims like “on-call should have spotted a 5% slow group immediately.” Examine how dashboard layout, access controls, segmentation, and alert rules obscured the signal.

### Acceptance-Testable Action Items

| Finding | Concrete Action | Illustrative Owner | Verification Method |
|---|---|---|---|
| Global p95 hid a 5% slow cohort. | Add dashboards/alerts by critical journey + region + payment method. | Observability owner | Drill slowing only card/region-a must trigger cohort alert even with green global p95. |
| Sample count behind p99 was unknown. | Display sample count, no-data state, and coverage on every quantile chart. | Monitoring owner | Zero-traffic cohort renders as insufficient data, never false green. |
| Timeouts omitted from success-only histogram. | Add client/edge timeouts and logical checkout good-event ratio. | Client + checkout owners | Dropping server responses in tests still registers failures/deadline misses. |
| Routing change shifted traffic mix. | Log cohort assignment at request time and annotate traffic shifts/deploys. | Platform owner | Pre/post flag comparison clearly surfaces cohort share shifts. |
| Histogram buckets too sparse near SLO. | Refine buckets or distribution engine around critical latency thresholds. | Observability owner | Estimated p95 checked against test datasets in target range. |
| Low-traffic cohort unverified before Resolved. | Add regional/method synthetic checkouts to recovery checklist. | Service owner | Game day on low-volume cohort blocks Resolved until E2E passes. |
| Failover slowed another cohort. | Add capacity guards and target-cohort latency checks post-shift. | Payment/platform owners | Failover drill confirms receiving cohorts stay within guards. |

Action items need **real owners, priorities, deadlines, tickets, and acceptance evidence** upon completion. “Created a dashboard” is incomplete if a similar game day still fails to surface impacted cohorts.

## 19. Common Mistakes

| Mistake | Why It Fails | How to Avoid It |
|---|---|---|
| **Green global p95 = all users healthy.** | A small cohort can be completely degraded without moving the global quantile. | Monitor critical cohorts and good-event ratios. |
| **Averaging per-pod p95 values.** | Quantiles cannot be combined by averaging quantiles. | Merge compatible distributions/histograms before computing quantiles. |
| **Trusting p99 on 5 requests.** | Tail quantiles on tiny samples swing wildly. | Display `n`, inspect raw samples, and check synthetics/outcomes. |
| **Lower p95 = every group improved.** | Traffic mix shifts can pull aggregates down even as every cohort degrades. | Compare fixed cohorts, counts, and traffic shares. |
| **Zero latency samples = healthy.** | Traffic may be blocked, telemetry broken, or all requests timing out. | No-data alerts, client/edge outcomes, active probes. |
| **Measuring only successful requests.** | Slowest requests time out/cancel and vanish from histograms. | Track deadline misses, timeouts, in-flight, and logical outcomes. |
| **Comparing app p95 directly with client p95.** | Differing sample sets and start/end boundaries. | Define boundaries explicitly; trace identical requests. |
| **Adding `user_id` labels to metrics.** | Cardinality explosion, cost, and PII exposure. | Keep labels bounded; use access-controlled drill-down. |
| **Checking only active cohorts post-rollback.** | Old cohorts may vanish solely because routing shifted elsewhere. | Inspect routing assignments and destination-route journeys. |
| **Auto-resolving when one alert clears.** | Another group/flow may still lag or lack data reconciliation. | Enforce recovery guards across all previously impacted cohorts. |
| **Treating p95 as root cause.** | Percentiles describe symptoms, not mechanisms. | Use traces, dependencies, and evidence-backed hypotheses. |
| **Announcing “everything recovered” when only cohort A recovered.** | Misrepresents scope and erodes trust. | Communicate per cohort with verified evidence. |

## 20. Short Runbook for On-Call

~~~text
1. STATE THE BOUNDARY
   Where is latency measured from and to? ms or s? Success-only?

2. READ DISTRIBUTION AND SAMPLE COUNT
   p50, p95, p99, histogram, n, and window length.

3. SEGMENT BY IMPACT
   Journey, region, payment method, version, and critical cohorts.

4. CHECK TRAFFIC MIX
   Total requests, cohort shares, logical operations, users/sessions.

5. CHECK MISSING SAMPLES
   Client timeouts, 5xx, 429, cancellations, in-flight, no-data.

6. VERIFY BUSINESS OUTCOMES
   Synthetic E2E, on-time transactions, queues, and data.

7. CLASSIFY SEVERITY AND COORDINATE
   Declare when impact/risk warrants; assign IC, Tech Lead, Comms, Scribe.

8. ISOLATE THE MECHANISM
   Per-cohort traces, dependencies, routing, deploys, retries, pools.

9. MITIGATE SAFELY
   Scope, owner, approver, rollback, expected metrics, next check.

10. VERIFY EVERY COHORT
    Tail latency + logical outcomes + timeouts + traffic shifts + data.

11. MONITORING / RESOLVED
    Stability window, owner, evidence, IC approval, distinct notice time.

12. LEARN
    Blameless postmortem, action owners, tests, and game days.
~~~

### Recovery Declaration Checklist

- [ ] Verified **exact cohorts previously impacted**, not just the global dashboard?
- [ ] Compared p50/p95/p99 **using the same latency and outcome definitions**?
- [ ] Every critical cohort has **sample count or synthetic verification**; data gaps explicitly noted?
- [ ] Tracked **timeouts, 429, 5xx, cancellations, in-flight, and deadline misses**?
- [ ] Assessed **traffic mix, routing shifts**, and cohorts receiving shifted load?
- [ ] Good-event ratio, logical checkouts, and reconciliation pass criteria?
- [ ] Queues/dead-letters/backlog pose no uncontrolled ongoing impact?
- [ ] Completed continuous stability window/business cycle per policy with assigned watcher?
- [ ] Technical Lead and required owners verified evidence; **IC approved Resolved**?
- [ ] Communications Lead stated accurate **scope and recovery time**, distinct from notification time?
- [ ] Residual risks and action items have owners, never hidden behind a Closed label?

## 21. Self-Check Exercises and Answers

### Exercise 1 — Computing p95 and p99 with Nearest Rank

Twenty completed requests comprise 10 at 100 ms, 5 at 120 ms, 3 at 300 ms, one at 1,500 ms, and one at 3,000 ms. By nearest rank, what are p95 and p99?

**Answer:** p95 is observation \(\lceil 0.95 \times 20\rceil = 19\) → **1,500 ms**. p99 is observation \(\lceil 0.99 \times 20\rceil = 20\) → **3,000 ms**. With `n=20`, p99 equals the single maximum observation, so stability must be treated cautiously.

### Exercise 2 — Can Aggregate p95 Hide 5% Slow Requests?

There are 9,500 requests ≤ 200 ms and 500 requests around 2,500 ms, all successful. Can overall p95 be ≤ 200 ms? Is the 500-request group healthy?

**Answer:** **Yes**, by nearest rank across 10,000 requests, position 9,500 remains in the fast group. **No**, the 500-request group is severely degraded with its own p95 near 2,500 ms. Always inspect cohorts and business impact.

### Exercise 3 — Traffic Mix Creating False Improvement

Before: 900 requests at 100 ms and 100 at 1,000 ms. After: 980 requests at 120 ms and 20 at 1,100 ms. Why did overall p95 drop even though both groups slowed down?

**Answer:** The slow group's share fell from 10% to 2%, placing observation 950 inside the fast group in the second period. Overall nearest-rank p95 drops from **1,000 to 120 ms**. Compare per-cohort p95, counts, and traffic shifts.

### Exercise 4 — Averaging Two p95 Values

Pod A has p95=100 ms across 100 requests; pod B has p95=2,000 ms across 10,000 requests. An engineer wants to compute \((100 + 2000)/2\) for overall p95. Correct?

**Answer:** **Incorrect.** Averaging two quantiles never yields the combined quantile, even when sample counts are known. Merge compatible distributions/histograms or calculate from raw samples.

### Exercise 5 — Zero Samples in a Cohort

After rolling back routing, the `card/region-a` dashboard shows zero requests for 20 minutes and blank p95. Can the cohort be marked recovered?

**Answer:** **Not yet.** Zero requests are not evidence of normal latency. Check routing, ingress, valid synthetic transactions, outcomes, and wherever traffic shifted; if data is insufficient, document that limitation and assign verification ownership.

### Exercise 6 — Great Success p95 While Timeouts Spike

In cohort B, successful-request p95 = 120 ms, yet 30% of users time out client-side. Is the system healthy?

**Answer:** **No.** Success-only histograms drop failed/slow attempts. Track client timeouts, deadline good-event ratio, completed/ingress rates, and business impact; classify incidents by real impact.

### Exercise 7 — Two Measurements with Different Endpoints

App p95 = 180 ms, client p95 = 1,500 ms. Can we conclude network p95 is exactly 1,320 ms?

**Answer:** **No.** The difference between two percentiles does not equal the percentile of per-request differences, and sample sets/boundaries may differ. Compare correlated request traces, queue/gateway/network/client spans, and retries.

### Exercise 8 — Tiny Segment with High Risk

A tenant makes 4 transactions/hour, and one gets double-charged. Since there aren't 100 requests for a stable p95, can it be ignored?

**Answer:** **No.** Data/financial risk is an independent trigger that never depends on percentile sample size. Triage urgently per policy, verify transactions, safeguard data, and note explicitly that p95 lacks sample confidence.

### Exercise 9 — High-Cardinality Metric Labels

A team wants to add raw `user_id`, `order_id`, and `trace_id` as histogram labels to measure per-customer p95. What is wrong with this?

**Answer:** These labels explode cardinality and risk exposing sensitive information. Use bounded cohort labels for time series and access-controlled logs/traces/queries for individual transaction investigation.

### Exercise 10 — Windows and Impact Duration

A cohort starts slowing at 09:02, alerts at 09:06, IC declares at 09:12, rolls back at 09:20, enters Monitoring at 09:30, resolves at 09:50, and notifies at 09:55. What are the detection delay and impact-to-recovery duration?

**Answer:** Detection delay is **4 minutes**; 09:02 to 09:50 is **48 minutes** per scenario convention. Rollback, Monitoring, and notification times are separate milestones that do not replace impact start/recovery.

### Exercise 11 — Which Cohorts Must Be Verified Before Closing?

Initially region A card checkout was slow; after rerouting, region A cards show good p95, yet region B e-wallets slow down because the fallback route overloaded. Can we resolve the overall incident?

**Answer:** **Not yet.** The mitigation shifted impact to another cohort. The IC must reassess scope/severity, add SMEs or workstreams, mitigate further, and verify both the newly impacted cohort and the original one before resolving globally.

### Exercise 12 — Choosing Better Checkout Metrics

A dashboard displays only HTTP 202 Accepted p95, consistently under 100 ms, while many orders take 15 minutes to confirm. What measurements should be added?

**Answer:** Measure **end-to-end business completion time**, logical checkouts completing within deadline, queue age, backlog, retries, and reconciliation data. HTTP 202 only confirms request receipt, not business completion.

## 22. Conclusion

**Percentiles reveal the shape of latency within a sample; cohorts reveal which users and journeys that sample represents.** p50 captures typical latency and p95/p99 expose slow tails, yet **a green aggregate p95 never guarantees every cohort is healthy**.

During performance incidents, always verify **measurement boundaries, sample counts, outcomes, timeouts, traffic mix, critical segments, and business results**. Never average percentiles or mistake missing data for recovery; never turn deploy-to-latency correlation into causation without proof. The Incident Commander confirms recovery only after previously affected cohorts and dependent paths pass runbook verification. Afterward, use blameless postmortems to improve alerting, SLIs, drill-down capability, rollout testing, and game days so previously hidden user cohorts surface immediately next time.
