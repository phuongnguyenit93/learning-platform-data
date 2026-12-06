# Detecting Unrepresentative Test Cohorts or Insufficient Traffic

## 1. Why Can a Test Cohort Lead to False Conclusions?

In module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, you learn to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checks, release observation, ensuring data compatibility, and rolling back on Kubernetes or cloud. With Canary and progressive delivery, decisions to ramp traffic must rest on data from the test cohort. If the Canary cohort does not represent real users or receives too few requests, metrics can look good even though the new version still fails when exposed to mainstream workloads.

For example, a Canary receives 5% traffic, yet most requests come from health checks and internal users. That group lacks payment transactions, large uploads, or tenants with complex data. A low error rate does not prove the release is safe for all of production. Another case: Canary gets 200 requests and records zero errors. That figure is insufficient to conclude a very low failure probability; a rare bug may simply not have appeared in a small sample.

Two distinct problems must be detected:

- **Unrepresentative cohort:** the traffic composition, users, tenants, devices, regions, or request types in the test group differ significantly from the population the release will serve.
- **Insufficient sample:** the number of requests, unique users, events, or observation duration is too small to evaluate guardrails with the required confidence.

A cohort can be both unrepresentative and too small. It can also be large yet skewed toward a single segment. Therefore, do not look solely at traffic weight or total request count; inspect sample composition, independence, telemetry data, and measurement sensitivity.

After this lesson, you can:

- Define the population, cohort, and appropriate assignment unit.
- Detect sample ratio mismatch and traffic skew.
- Compare the cohort against production traffic across key segments.
- Calculate required traffic volume and observation duration.
- Understand confidence intervals, statistical power, and small-sample limits.
- Distinguish low traffic from telemetry or attribution errors.
- Design guardrails across requests, users, tenants, regions, and business outcomes.
- Decide to hold, extend, expand, or abort a Canary based on evidence.
- Plan for low-traffic services or rare events.

## 2. Population, Cohort, and Experimental Units

Before splitting traffic, define who or what the release is meant to represent.

- **Population:** the entire set of users, requests, tenants, or workloads the new version is expected to serve.
- **Cohort:** a group assigned to a treatment, such as stable or Canary.
- **Unit of assignment:** the unit used to split groups, e.g., user ID, tenant ID, device ID, or request ID.
- **Unit of analysis:** the unit used to compute metrics, e.g., request, session, order, or user.
- **Exposure:** the first time or count of times a unit actually interacts with the new version.

These units are not necessarily identical. If one user sends 1,000 requests, counting all 1,000 requests as 1,000 independent observations can overstate statistical certainty because requests from the same user have correlated behavior.

### 2.1. Choosing the Right Unit of Assignment

| Unit | Suitable When | Risks to Consider |
| --- | --- | --- |
| Request | Each request is independent and needs no state across calls | One user may bounce between stable and Canary |
| User/account | Consistent experience across sessions is needed | User activity levels vary unevenly |
| Tenant/organization | Data, quotas, and behavior are tied to tenants | Tenant count may be small; tenant sizes vary |
| Session | Consistency is needed within a single session | One user may switch cohorts across sessions |
| Device/client | Bugs depend on OS, app version, or device | One user may own multiple devices |

Choose the unit based on how the system stores state and the outcome being measured. If checkout, sessions, or carts require consistency, randomizing by user/tenant is usually better than per-request randomization. If a service is stateless and requests are independent, request-level splitting may be acceptable.

### 2.2. Sticky Assignment

Use a deterministic hash on a stable identifier or persist cohort assignments so a unit consistently routes to the same version during the experiment. Check:
- Is the identifier stable and non-reused?
- Do anonymous users switch cohorts after logging in?
- Do retries preserve the same cohort?
- Is a tenant unintentionally split across two versions?
- Do cache keys, session stores, and cookies preserve assignment?

Do not use IP address as the default assignment unit if many users share NAT or IPs change frequently.

## 3. What Makes a Cohort Representative?

A representative cohort has composition and behavior sufficiently close to the target population along dimensions that can influence release outcomes. It does not need to match every attribute identically; identify in advance the dimensions tied to logic, dependencies, data, and performance.

### 3.1. Dimensions to Compare

| Dimension | Examples | Why It Matters |
| --- | --- | --- |
| Request type/route | Search, checkout, upload, report | Code paths and dependencies differ |
| User/account tier | Free, paid, enterprise | Permissions, quotas, and traffic patterns differ |
| Tenant size | Small, medium, large | Datasets and concurrency differ |
| Region/zone | APAC, EU, US | Latency, routing, and dependencies differ |
| Device/client | Web, iOS, Android, app version | Protocols and payloads differ |
| Authentication | Anonymous, OAuth, SSO, MFA | Authentication paths differ |
| Data shape | Few/many records, legacy/new schema | Can trigger compatibility bugs |
| Traffic intensity | Low, normal, peak | Queues, caches, and saturation differ |
| Time pattern | Peak hours, weekends, batches | Time-dependent impacts |
| Business outcome | Payment, order, refund, export | Bugs may appear only in specific journeys |

### 3.2. Comparing Mix Rather Than Totals Alone

Suppose the population is 60% search, 25% checkout, and 15% upload. Yet Canary sees 90% search, 8% checkout, and 2% upload. Total requests may be large enough, yet they fail to represent high-risk flows.

Compute each segment's share in stable and Canary:

\[
Share_{segment} = \frac{Requests_{segment}}{Requests_{total}}
\]

Compare absolute differences or ratios between shares. Set deviation thresholds based on each segment's impact; do not apply one generic threshold to every service.

### 3.3. Stratification

If traffic varies by region, client, or route, stratify cohorts along key dimensions to guarantee each group gets adequate coverage. Canary can be split by:
- A percentage within each region.
- A percentage within each route or request class.
- Selected tenants across different tiers.
- Supported client versions.

You do not necessarily need to raise Canary to 5% of total traffic if that 5% still omits critical segments. The goal is controlled, representative exposure.

### 3.4. Do Not Force Representation on High-Risk Segments

Some tenants or workflows may be too critical or sensitive for random Canary inclusion. Create separate cohorts with approvals, suitable test data, or tenant-based rollout rings. Explicitly document which groups have been tested and which remain unverified.

## 4. Signs of an Unrepresentative Cohort

One or more of these signs should pause promotion decisions until the cause is understood:

- Canary traffic mix diverges sharply from stable across routes, regions, or clients.
- Canary mainly receives health checks, synthetic traffic, or internal users.
- One large tenant dominates Canary request volume.
- Canary receives no requests to key endpoints or dependencies.
- Authenticated/anonymous request ratio is abnormal.
- A client version or device family is missing.
- Cohort assignment flips between requests from the same user/session.
- Retries, cache hits, or bot traffic skew request counts.
- Hash-routed traffic skews due to uneven identifiers.
- One group shows low latency because it receives only small payloads or warm cache hits.
- Traffic occurs off-peak while the release will run through peak hours.
- Canary receives no batch jobs, scheduled jobs, or critical event replays.

### 4.1. Sample Ratio Mismatch (SRM)

SRM occurs when the observed ratio between cohorts differs significantly from the expected allocation ratio. For example, configured for 10% Canary, yet after filtering invalid requests, data records only 4% in Canary and 96% in stable.

SRM can stem from:
- Routing rules or hashes not behaving as intended.
- One cohort having more requests dropped prior to instrumentation.
- Event logging working on only one version.
- Retries or redirects causing one request to be counted multiple times.
- Unstable user/tenant assignment.
- Data filters excluding cohorts unevenly.

SRM does not itself prove the release has bugs, but it renders comparisons untrustworthy. Inspect assignment, routing, logging, and denominators before analyzing outcomes.

### 4.2. Checking for SRM

With randomized assignment and independent observations, use a chi-square or binomial test to compare observed counts against expected counts. Tests must use the true assignment unit and eligible population. If stratified, calculate expected counts per stratum.

Do not apply a mechanical p-value to seasonal traffic or non-random assignments. Inspect both practical magnitude and technical causes.

## 5. Distinguishing Low Traffic from Missing Telemetry

Zero metrics do not mean zero errors. Before concluding Canary has low traffic, inspect the observability pipeline.

### 5.1. Layers to Verify

1. **Routing:** are requests actually sent to Canary?
2. **Identity:** are version labels or release IDs attached to requests?
3. **Instrumentation:** does the app emit metrics/logs/traces identically to stable?
4. **Collection:** do collectors scrape or ingest Canary telemetry?
5. **Transport:** are telemetry exporters, networks, and queues working?
6. **Query:** do dashboards filter the right namespace, version, and time window?
7. **Aggregation:** do denominators deduplicate or mis-filter requests?

### 5.2. Signs of Missing Telemetry

- Load balancer shows traffic while application metrics read 0.
- Logs show requests yet metric counters do not increment.
- Canary lacks version labels or release IDs.
- Collectors report scrape errors or dropped samples.
- Dashboards use selectors matching only the stable deployment.
- Metrics appear later than the analysis window.
- Trace sampling differs between stable and Canary.

### 5.3. Cross-Checking Independent Sources

Compare request counts across load balancers, ingress, application counters, and tracing. Small discrepancies can arise from retries, health checks, or sampling; large discrepancies require explanation. Identify which source is authoritative for traffic assignment and which serve only as supporting telemetry.

Do not use trace sample counts as request denominators when tracing is sampled. Do not use log line counts as request counts if logs can drop or emit multiple lines per request.

## 6. When Is a Sample Considered Sufficient?

A sample is sufficient when it provides enough information to evaluate guardrails and detect changes the organization cares about within acceptable risk bounds. There is no fixed request count valid for every service.

Determine per metric:
- Denominator: count of requests, users, tenants, transactions, or jobs.
- Numerator: count of errors or events to measure.
- Baseline rate and worst acceptable increase.
- Desired margin of error or confidence interval.
- Statistical power if comparing two cohorts.
- Required time span to cover workload cycles.
- Critical segments requiring their own sample.

### 6.1. Do Not Lump All Metrics Under One Threshold

Latency p95, error rate, crash rate, payment failure, and duplicate orders have different distributions. A Canary with 10,000 requests may suffice for overall latency yet remain insufficient for rare events or low-traffic tenants.

### 6.2. Confidence Intervals

An observed error rate is an estimate, not a certain true value. Confidence intervals express estimation uncertainty. When samples are small, intervals are wide; do not promote merely because a point estimate sits below threshold.

For rare error rates, if 0 errors are observed in \(n\) independent requests, the approximate "rule of three" estimates the 95% upper bound of the error rate as roughly:

\[
p_{upper} \approx \frac{3}{n}
\]

For instance, 0 errors in 300 requests is still compatible with a true error rate near 1% at the 95% upper bound. 0 errors in 3,000 requests yields an upper bound near 0.1%. This approximates binary events and independent observations; if requests from the same user/tenant correlate, account for clustering or choose an appropriate unit of analysis.

### 6.3. Estimating Sample Size for a Proportion

To estimate a proportion \(p\) within margin of error \(E\) at a chosen confidence level, the approximate formula for independent trials is:

\[
n \approx \frac{z^2 p(1-p)}{E^2}
\]

Where \(z\) is the standard normal quantile for the confidence level. When \(p\) is unknown, \(p = 0.5\) gives a conservative single-proportion estimate. This estimates one proportion; comparing stable versus Canary requires two-group sample sizing based on effect size and statistical power.

### 6.4. Power and Minimum Detectable Effect

When comparing two cohorts, decide the minimum detectable effect (MDE) and probability of detecting it if it truly exists (power). Detecting a very small error-rate increase requires larger samples. With low traffic, not every MDE is achievable within a single release window; you must then acknowledge insufficient evidence or choose another risk-control approach.

### 6.5. Independent Samples and Clustering

If 10,000 requests come from 20 tenants, the data may be less diverse than 10,000 requests from thousands of tenants. Requests from the same user or tenant often correlate. In that case, effective sample size is smaller than raw request count. Analyze by user/tenant, use cluster-aware methods, or apply a design effect adjustment based on data properties.

## 7. Observation Duration and Seasonality

Sufficient request counts compressed into a few minutes can still miss:
- Peak and off-peak hours.
- Hourly/daily batch jobs.
- Weekends or weekdays.
- Token/session expiration windows.
- Cache cold starts and cache refreshes.
- Post-timeout retries.
- Delayed events, queue replays, or reconciliation.
- Extended payment, refund, or settlement flows.

Choose an observation window long enough to cover the behaviors under test. Low-traffic services may need hours or days. However, never extend a Canary indefinitely without an owner, expiry, and capacity budget.

### 7.1. Two Simultaneous Conditions

A gate can require both:
- Minimum sample: minimum requests/users/transactions.
- Minimum duration: minimum observation time.

Promote only when both criteria are met and telemetry is valid. If the sample is met quickly before the window covers peak hours, keep observing. If duration expires without enough sample, transition to hold/insufficient evidence per policy.

### 7.2. Periodic Traffic

Compare the same time of day/week when seasonal effects exist. If stable and Canary run concurrently, use the concurrent control group to reduce the impact of shared fluctuations. When traffic is too low for strong concurrent controls, before/after comparisons must adjust for seasonality and clearly state uncertainty.

## 8. Segment Analysis and Simpson's Paradox

Aggregate metrics can hide a broken segment. For example, Canary receives many easy requests and few complex ones, making aggregate latency lower than stable even though per-segment latency is higher inside every segment. This reversal caused by shifting sample composition is commonly known as Simpson's paradox.

### 8.1. Analyzing by Strata

At minimum, break down dimensions affecting code paths:
- Route/endpoint.
- Region/zone.
- Client type/version.
- User/tenant tier.
- Payload size or operation type.
- Auth mode.
- Dependency/backend.

### 8.2. Comparing Within the Same Segment

Compare stable and Canary within each stratum before aggregating. If mixes differ, standardize using population weights:

\[
Metric_{standardized} = \sum_i w_i \times Metric_i
\]

Where \(w_i\) is the segment's weight in the target population, not the arbitrary weight in Canary. Choose metrics that aggregate validly; percentiles cannot be summed or simply averaged from sub-percentiles. For p95, aggregate histograms/buckets or appropriate distribution data to compute overall percentiles.

### 8.3. Avoiding Arbitrary Multi-Dimensional Slicing

Pre-select key segments based on risk and product behavior. Testing dozens of slices post-hoc increases the chance of finding random differences. Clearly label exploratory findings and confirm them on fresh samples or pre-specified analyses.

## 9. Traffic Weight Does Not Equal a Representative Sample

Configuring 5% traffic describes only how routing distributes along one criterion. It does not guarantee:
- 5% of unique users are selected.
- Every route sends 5% of requests to Canary.
- Every region gets 5% exposure.
- 5% of transactions carry the same value or risk.
- Canary receives enough traffic across the full observation window.

### 9.1. Request-Based vs. User-Based Split

Request-based splitting can send the same user across both versions. User-based splitting gives a more consistent experience, yet request counts may not equal exactly 5%. State explicitly whether the measured ratio is request share, user share, tenant share, or transaction share.

### 9.2. Sticky Sessions and Routing

Session affinity can skew request distributions if certain sessions generate heavy request volumes. Hash keys can skew if a few identifiers dominate traffic. Cross-check configured weight against actual routed requests by version.

### 9.3. Traffic Mirroring

Traffic mirroring helps test behavior and compatibility by sending copies of requests to a test version. However, mirrored traffic is not equivalent to a real cohort:
- Mirrored responses usually do not return to users.
- Side effects can execute twice if systems are unisolated.
- Sensitive data must be protected.
- Mirroring does not directly measure user experience or business conversion.
- Mirror load can alter backend capacity.

Use mirroring to verify specific behaviors, never as a complete replacement for real Canary evidence.

## 10. Checking Data Quality and Attribution

Before running statistical analyses, ensure data is recorded accurately.

### 10.1. Denominator

Define eligible requests precisely. Exclude health checks, bots, duplicate retries, or internal tests only per predefined policy. Do not alter filters after seeing results, as that introduces bias.

### 10.2. Numerator

Define error events clearly: HTTP 5xx, timeouts, validation failures, system-caused payment declines, duplicate writes, or legitimate business rejections. Do not lump all 4xx responses into system errors if they represent normal invalid input.

### 10.3. Version Attribution

Each request/transaction must carry the release/version that actually processed it. If requests traverse gateway, service mesh, workers, and downstream services, identify which components run the new version. Avoid relying solely on ingress labels if downstream workers belong to a different release.

### 10.4. Delayed Outcomes

A request may spawn an event or transaction that completes minutes or hours later. Do not close the sample window before outcomes mature. Track event-time, processing-time, and lateness.

### 10.5. Duplicate and Missing Events

Check idempotency keys, event IDs, and duplicate instrumentation. Compare counts between sources and sinks; if the telemetry pipeline drops or duplicates events, error rates will be distorted.

## 11. Guardrails for Canary and Progressive Delivery

Each stage needs quantitative gates and data-validity conditions. A good gate specifies not only thresholds, but also sample sizes, time windows, cohort coverage, and behavior when metrics are missing.

### 11.1. Conceptual Gate Example

~~~yaml
canary_gate:
  stage: 5_percent
  minimum_duration: 15m
  minimum_requests:
    total: 5000
    per_critical_route: 300
  minimum_unique_units:
    users: 500
    tenants: 20
  representativeness:
    check_sample_ratio: true
    check_route_mix: true
    check_region_coverage: true
    max_share_deviation: 5_percentage_points
  guardrails:
    server_error_rate: "within_slo"
    p95_latency: "within_slo"
    critical_business_failure: 0
  telemetry:
    required: true
    max_data_delay: 2m
  on_insufficient_sample: hold
  on_invalid_telemetry: hold
  on_critical_failure: abort
~~~

This is an illustrative policy, not a rollout controller manifest schema. Numbers like 15 minutes, 5,000 requests, 500 users, and 20 tenants are explanatory examples; tune them based on traffic, MDE, SLOs, risk, and workload correlation. Max share deviation thresholds must also be evaluated per segment rather than applied blindly across all cases.

### 11.2. Distinguishing Pass, Fail, and Insufficient Evidence

- **Pass:** sample and telemetry are valid; predefined guardrails pass.
- **Fail:** a guardrail is breached or a critical failure occurs.
- **Insufficient evidence:** sample is too small, cohort is skewed, telemetry is broken, or the observation window is incomplete.

Never turn insufficient evidence into a pass. Do not declare failure solely because traffic is low if no errors occurred; hold to gather more evidence.

### 11.3. Critical Guardrails

Some events demand immediate abort, such as duplicate payments, data corruption, or security boundary violations. Do not wait for full sample size once a predefined critical-severity event is observed.

### 11.4. Per-Version Metrics

Separate stable and Canary metrics by version/release ID. For traffic share, use actually routed requests. For error rate, use matching numerators and denominators. For latency, compare distributions across identical request types instead of comparing only one aggregate p95.

## 12. Decisions When Traffic Is Insufficient

If Canary does not reach minimum sample within the observation window, several options exist. Choose based on risk and ability to gain information, not the desire to finish the release quickly.

### 12.1. Hold and Extend Within Bounds

Hold current traffic weight and keep collecting until a defined deadline. Assign an owner, maximum observation window, and resource budget. If sample remains short at the deadline, close the stage as insufficient evidence and require a new decision.

### 12.2. Controlled Cohort Expansion

You may raise traffic or add segments to gather sample faster if:
- Current guardrails show no signs of failure.
- Stable has sufficient capacity to absorb traffic back.
- Dependencies and connection budgets are adequate.
- The newly included cohort is representative.
- Clear approvals and rollback triggers exist.

Do not raise traffic solely to hit sample counts if expansion itself pushes blast radius beyond acceptable limits.

### 12.3. Supplemental Testing

When production traffic is low, supplement with:
- Load tests using a representative request mix.
- Synthetic transactions covering critical journeys.
- Contract/integration tests.
- Replay of anonymized, authorized data.
- Shadow traffic with controlled side effects.
- Targeted tests for rare tenants/clients/regions.

These methods add evidence but do not fully replace production cohorts, which can differ in data shapes, concurrency, external dependencies, and user behavior.

### 12.4. Choosing a More Suitable Strategy

If sufficient sample cannot be obtained in reasonable time, consider ring-based or controlled tenant rollouts, Blue-Green with smoke tests and fast rollback, or small-batch Rolling Updates with strong guardrails. Explicitly document remaining uncertainty and the risk-acceptance decision.

## 13. Decisions When the Cohort Is Unrepresentative

If a cohort is skewed, simply extending duration does not help because more requests from the same segment do not fix missing coverage.

Steps:
1. Identify which dimensions are missing or overrepresented.
2. Check routing keys and assignment logic.
3. Check SRM, filters, logging, and attribution.
4. Choose stratification or add cohorts.
5. Set minimum samples for each critical stratum.
6. Restart the observation window or create a new stage.
7. Compare by strata and population weights.
8. Promote only when coverage aligns with risk.

If a segment receives no production traffic, explicitly note it is unverified. Use targeted tests or approved rollout rings for that segment.

## 14. Observing After Increasing Traffic

After promoting a stage, continue verifying representativeness and sample sufficiency. Traffic mix can shift as Canary percentage increases or cohorts expand.

Monitor:
- Configured traffic weight vs. actual request share.
- Unique user/tenant exposure.
- Request mix by route/region/client.
- Error numerator/denominator by version.
- p95/p99 latency by route and payload class.
- Connection pools, queue lag, and downstream saturation.
- Business outcomes and delayed events.
- SRM and missing telemetry.
- Data freshness and event duplication.

Each stage needs stabilization time after weight increases because caches, connection pools, and workers may require warmup. Do not pool metrics across stages if population or traffic conditions changed without adjusting the analysis.

## 15. Step-by-Step Diagnostic Procedure

When dashboards indicate insufficient Canary sample or unrepresentative cohorts:

1. **Freeze promotion:** hold the current stage while investigating.
2. **Check routing:** verify actual traffic reaching each version.
3. **Check assignment:** verify unit stickiness and proper distribution.
4. **Check SRM:** compare expected against observed cohort counts.
5. **Check mix:** compare routes, regions, clients, tenants, and request classes.
6. **Check telemetry:** cross-check LB, ingress, app metrics, logs, and traces.
7. **Check data quality:** denominators, duplicates, filters, and delayed events.
8. **Check sample:** requests, unique units, event counts, duration, and confidence intervals.
9. **Choose action:** hold, extend, repair instrumentation, rebalance cohort, expand safely, or abort.
10. **Record decision:** save evidence, owner, deadline, and rationale.

Do not change routing, filters, and thresholds simultaneously, as doing so makes it hard to tell which change altered the outcome. Record each change and start a fresh stage/evaluation window when needed.

## 16. Example Analysis of a Skewed Cohort

An API service has a traffic mix of:
- Search: 70%.
- Checkout: 20%.
- Upload: 10%.

Canary receives 10% traffic, yet its observed mix is:
- Search: 95%.
- Checkout: 4%.
- Upload: 1%.

Canary has 20,000 requests and an overall error rate of 0.2%, lower than stable's 0.5%. However, checkout is the highest-risk flow with only 800 requests; upload has only 200 requests. Overall results are dominated by search.

Required actions:
1. Check whether route weights apply uniformly.
2. Check whether retries or client compatibility cause checkout/upload requests to bypass Canary.
3. Compare errors and latency within each route.
4. Define minimum samples for checkout and upload.
5. If traffic is safe enough, adjust cohorts to achieve per-route exposure.
6. Hold the stage until critical routes have sufficient evidence.
7. If upload traffic is too low, run dedicated upload tests and note insufficient production evidence.

You cannot conclude the release is safe for checkout/upload just because total Canary requests are large and aggregate error rate is low.

## 17. Example Analysis of a Small Sample

Canary receives 300 requests with zero errors. Someone proposes promoting because observed error rate is 0%.

Using the rule of three:

\[
p_{upper} \approx \frac{3}{300} = 1\%
\]

This means a 300-request sample still cannot rule out a true error rate near 1% at the approximate 95% upper bound. If SLOs demand much lower error rates, this sample is insufficient.

If Canary receives 3,000 error-free requests:

\[
p_{upper} \approx \frac{3}{3,000} = 0.1\%
\]

Uncertainty drops, yet you must still check whether requests are independent, representative, cover critical routes, and span sufficient duration. If all 3,000 requests came from a single tenant or one request type, the sample remains unrepresentative.

## 18. Lab Exercise: Deciding to Hold or Promote a Canary

A checkout service deploys Canary at 5%. After 20 minutes, the dashboard shows:
- Stable: 40,000 requests.
- Canary: 1,200 requests.
- Canary error rate: 0.1%.
- Stable error rate: 0.4%.
- Canary receives 95% of its requests from one region.
- Stable receives 45% of its requests from that region.
- Canary has 90% search/read-only requests.
- Checkout has only 80 requests in Canary.
- Payment failure metrics arrive delayed by ~10 minutes.
- Load balancer shows 5% configured traffic weight.

Answer:

1. Are total Canary requests enough to conclude the release is safe?
2. Is the cohort representative by region and route?
3. Can SRM be concluded solely from 5% configured weight and 1,200/40,000 observed counts? What additional data is needed?
4. How do delayed payment metrics affect the decision?
5. Should you hold, extend, expand, or abort?
6. What telemetry/routing checks are needed?
7. What conditions must be met before promoting to the next stage?

### Reference Solution Approach

Do not promote based solely on aggregate error rate. Canary shows clear mix skew: 95% concentrated in one region versus 45% in stable; search/read-only accounts for 90%, while checkout has only 80 requests. Payment failure metrics have not matured due to the 10-minute lag. This involves both representativeness issues and insufficient evidence.

Hold the stage at 5% while checking routing and attribution. Compare eligible requests over the same time window, exclude health checks/internal traffic per predefined filters, and verify actual request share by route/region. Wait for payment outcomes to mature. Define required minimum checkout transactions and unique users/tenants. If checkout coverage can be increased safely within blast radius limits, add a controlled cohort and monitor it separately. If traffic cannot meet thresholds by the deadline, close evaluation as insufficient evidence, supplement with targeted tests, or propose a different rollout strategy.

Promote only when telemetry is valid, cohort coverage meets requirements, critical routes have sufficient samples, payment outcomes have matured, and per-stratum guardrails pass. If severe payment failures or data integrity issues appear, abort per policy even if total sample is incomplete.

## 19. Cohort Design and Evaluation Checklist

### Before Canary

- [ ] Define population, unit of assignment, and unit of analysis.
- [ ] Select stable assignment or appropriate sticky cohorts.
- [ ] Identify key routes, regions, clients, tenants, and data strata.
- [ ] Define eligible requests and filters before viewing results.
- [ ] Set minimum sample and minimum duration per metric.
- [ ] Define MDE, confidence level, and power for comparisons.
- [ ] Define critical events triggering immediate abort.

### During Canary

- [ ] Compare configured weight against actual routed traffic.
- [ ] Check SRM and assignment consistency.
- [ ] Compare mix by route, region, client, and tenant.
- [ ] Check telemetry freshness, dropped samples, and attribution.
- [ ] Track numerator, denominator, and unique units.
- [ ] Analyze by strata before looking at aggregate metrics.
- [ ] Wait for delayed outcomes to mature.
- [ ] Hold the stage when sample or telemetry is insufficient.

### Before Promoting or Closing a Stage

- [ ] Samples met for every metric and critical stratum.
- [ ] Cohort is representative or unrepresented segments are explicitly noted.
- [ ] Confidence intervals/MDE align with risk.
- [ ] No unexplained SRM or data quality issues.
- [ ] Guardrails pass across the required observation window.
- [ ] Stable has capacity to absorb traffic back.
- [ ] Decision includes owner, timestamp, and evidence.

## 20. Operational Principles

Canary provides useful evidence only when the test cohort matches population composition and provides enough samples to evaluate guardrails. Traffic weight is a routing setting, not proof of a representative cohort. Total request count also cannot replace unique users/tenants, critical route coverage, and observation duration.

Define population, assignment unit, denominator, numerator, strata, minimum sample, minimum duration, and MDE before release. Verify SRM, routing, telemetry, and data attribution before comparing metrics. Analyze by segment to prevent aggregate metrics from hiding failures. For small samples, express uncertainty via confidence intervals; never treat zero observed errors as zero risk.

When evidence is lacking, hold the stage or close as insufficient evidence at the deadline. Only expand cohorts when blast radius, capacity, and rollback are controlled. If production traffic cannot generate needed samples, use supplemental tests or bounded rollout rings and document unverified risk.
