# Choosing the Observation Unit by Request, Incident, or Uptime

A reliability test result can look very good or very bad depending on how it is counted. If counted by request, a prolonged incident can generate thousands or millions of failed requests. If counted by incident, that entire outage may be just one event. If measured by uptime, we know how long the service was unresponsive, but we may not see the full number of affected users or transactions.

No single observation unit fits every question. Before collecting or analyzing data, you must define what you want to conclude: the probability of a request failing, the frequency of incidents, outage duration, availability percentage, or the degree of user impact. The observation unit, denominator, and inference method must match that question.

## 1. Distinguishing Question, Observation Unit, and Inference Unit

Three concepts are often conflated:

- **Observation unit:** the entity that each data row or measurement describes, such as a request, an incident, an operating minute, an instance, or a tenant.
- **Analysis unit:** the entity that is aggregated or fed into a statistical model. This unit may be the same as the observation unit, or it may be a group of requests per day, an incident per region, or an hourly service window.
- **Inference unit:** the scope to which the conclusion is intended to apply, such as all eligible requests in a month, incidents of a service over a year, or the availability of a deployment region.

For example, logs have one row per request, but the question is "how many independent incidents does the service experience per month?" Counting failed log rows will not answer that question. Many requests can fail together due to a single incident.

Before choosing a unit, write the question as a quantity to estimate, commonly called an estimand:

| Question | Estimand | Appropriate unit |
|---|---|---|
| How likely is an eligible request to fail? | Request error rate | Request |
| How frequently does the service experience severe incidents? | Number of incidents per amount of time or exposure | Incident and exposure time |
| How long does an incident typically last? | Incident duration distribution | Incident |
| What percentage of time is the service available? | Proportion of time meeting criteria | Time interval |
| How many users or transactions are affected? | Business impact scope | User, tenant, or transaction |

The observation unit must be defined clearly enough that two independent analysts can produce the same dataset.

## 2. When to Observe by Request

### 2.1. Appropriate Questions

Request is the right unit when you need to evaluate the behavior of individual service calls:

- Request success or failure rate.
- Latency distribution and p50, p95, p99 percentiles.
- Timeout, retry, overload rejection, or error rates by type.
- Differences across routes, methods, regions, tenants, or transaction types.
- Impact of a change on per-request experience.

For example, a request-based SLI can be:

Success rate = number of successful eligible requests / total number of eligible requests.

You must define which requests belong in the denominator. If only completed requests are counted and timeouts or dropped connections are omitted, the success rate may be inflated. Requests intentionally rejected due to load shedding also need to be classified according to the SLI definition, not automatically removed from the denominator.

### 2.2. Defining an Eligible Request

A request record should contain fields sufficient for classification:

- Request ID or correlation ID.
- Start and end timestamps.
- Normalized route or operation.
- Outcome: success, error, timeout, rejected, or unknown.
- Error type and error-originating component if known.
- Authenticated region, instance, version, and tenant.
- Whether retries occurred, retry count, and final outcome.
- Processing time and wait time.
- Flag identifying whether the request falls within the SLI or experiment scope.

One business operation may generate multiple requests due to retries. If the question is "the failure rate of API calls," each call can be a unit. If the question is "the failure rate of business transactions," calls sharing the same transaction or idempotency key must be grouped into one business unit. The two denominators answer two different questions.

### 2.3. Strengths and Limitations

Strengths of request-level observation:

- Large number of observations, easy to break down by route and time.
- Directly reflects call-level experience.
- Well-suited for error rates, latency, and throughput.
- Supports before/after change comparisons when traffic and measurement are comparable.

Limitations:

- Requests during the same incident are typically correlated, not independent.
- Requests differ in cost and importance.
- High traffic volume can let certain time periods or tenants dominate overall results.
- Retries can make one business error appear as multiple request errors or mask errors if a retry succeeds.
- Sampling only successful requests or stored traces can introduce bias.

Do not interpret 10 million requests as 10 million independent trials if many requests share a node, share a database, or pass through the same incident. A large sample count does not automatically make a narrow confidence interval trustworthy.

## 3. When to Observe by Incident

### 3.1. Appropriate Questions

Incident is the right unit when you want to understand reliability at the event level:

- How many incidents occur in a month or a year?
- How does the frequency of severe incidents change after an improvement?
- How long are time to detect, time to mitigate, and time to recover?
- Do incidents recur on the same dependency or same root-cause category?
- How many requests, users, tenants, or regions does each incident affect?

An incident needs start and end rules. For example, it might start when an SLI continuously breaches a threshold for a defined period, and end when the service returns within threshold and remains stable for a confirmation window. These rules must be defined in advance; otherwise, one degradation wave may be split into multiple incidents or multiple independent incidents may be merged into one.

### 3.2. Data Fields to Record

An incident record can include:

- Unique Incident ID.
- Start, detection, acknowledgment, mitigation, and end timestamps.
- Affected service, region, dependency, and version.
- Root cause if identified; if not, record as unknown.
- Severity level and classification criteria.
- Impact duration.
- Failed request count, total requests during that period, and error rate.
- Number of affected tenants/users/transactions.
- Target RTO/RPO and actual results if data recovery was involved.
- Action start time, service recovery time, and backlog stabilization time.
- Whether there are related or recurring incidents.

Do not use a root cause recorded after investigation as a selection criterion for incidents if that label was unavailable at measurement time. You can analyze by cause after classification, but you must retain events with unknown causes to avoid filtering out difficult cases.

### 3.3. Strengths and Limitations

Strengths:

- A prolonged wave of errors is counted as one event instead of thousands of spurious events.
- Well-suited for evaluating incident frequency, duration, severity, and recoverability.
- Helps compare failure modes and dependencies.
- Can be used to build inter-incident time distributions.

Limitations:

- Incident counts are usually small, so estimates have large uncertainty.
- Incident grouping/splitting rules can strongly affect results.
- Incidents vary in severity and exposure.
- A single incident record can obscure many smaller requests or transactions inside it.
- Ongoing incidents at the end of a period are incomplete observations and should not be assigned a final duration as if known.

Incident is the right unit for counting outage episodes, but it does not replace request-level observation when measuring request error rates.

## 4. When to Observe by Uptime

### 4.1. Appropriate Questions

Time units are appropriate when the question concerns availability and outage impact by duration:

- What percentage of time does the service meet its criteria?
- How many unavailable minutes occur per month?
- Do 1-minute, 5-minute, or 1-hour windows meet the SLO?
- How long do degradations last, and do they repeat periodically?
- Does the service maintain availability over long periods?

A time-based SLI can be calculated as:

Availability = eligible time considered available / total eligible time.

If the measurement window spans 30 continuous days, total duration is 43,200 minutes. If there are 43 unavailable minutes by definition, time-based availability is:

1 - (43 / 43,200) = approximately 99.9005%.

This result describes a proportion of time. It does not indicate that all requests during available time succeeded, nor how many users were affected during the 43 minutes of outage.

### 4.2. Choosing Time Resolution

Data can be aggregated by second, minute, hour, or day. Resolution must be fine enough to detect significant events without creating a false sense of precision.

- A 1-second window can detect brief outages, but is sensitive to noise and probe failures.
- A 1-minute window makes trends easy to read but can smooth over a brief outage.
- A 5-minute or 1-hour window fits some operational SLOs, but can hide brief error spikes.
- Daily or monthly aggregation suits long-term SLO reporting, but is insufficient for root-cause investigation.

If a minute is marked "available" when only a single probe succeeds, that definition can hide the fact that most requests during that minute failed. You must specify probe count, success threshold, and how missing data is handled.

### 4.3. Eligible Time Intervals and Planned Maintenance

The denominator must be defined in advance:

- Use continuous calendar time or only committed service hours?
- Is planned maintenance excluded from the SLO?
- Are unprovisioned regions or tenants in scope?
- Are telemetry gaps counted as unavailable, unknown, or excluded?
- Is the service considered available if the health endpoint responds while business operations fail?

Do not exclude time intervals merely due to missing observation data. If you cannot prove the service met criteria, classify the interval as unknown or according to the defined SLI policy. Silently dropping intervals from the denominator makes availability look better.

## 5. One Incident, Three Units, Three Answers

Suppose a service experiences a database incident for 10 minutes. During that period:

- 60,000 requests arrive.
- 18,000 requests fail or time out.
- 42,000 requests succeed.
- One incident is opened and later closed.
- The service fails to meet criteria for 10 minutes out of a 30-day measurement window.

Three perspectives:

| Unit | Result | Question answered |
|---|---|---|
| Request | 18,000 / 60,000 = 30% request errors during the incident window | To what extent were requests affected? |
| Incident | 1 incident, duration 10 minutes | How many incidents occurred and how long did the incident last? |
| Time | 10 unavailable minutes out of 43,200 minutes | What is the availability rate for the 30-day window? |

If you count only requests, you may see a high error rate during those 10 minutes without knowing whether it was one outage or many isolated errors. If you count only incidents, you do not know whether 100 or 18,000 requests were affected. If you compute only availability, you do not know which critical transactions failed.

Therefore, a reliability report often needs all three perspectives. However, you must not add or merge denominators as if they shared a single unit. Each result must carry its own label and definition.

## 6. Correlation and the Risk of Double-Counting Evidence

### 6.1. Pseudoreplication: Many Requests but Few Independent Events

Suppose a database fails once and causes 50,000 requests to fail. If each request is treated as an independent trial of the database's failure probability, you will overestimate the amount of evidence. Those requests failed together due to a common cause; they are not 50,000 independent database failures.

Using multiple observations that share a common source of impact and analyzing them as independent observations is called pseudoreplication. It can produce artificially small standard errors and narrower confidence intervals than reality.

The unit of independence depends on the question:

- Evaluating per-request experience: request is the outcome measurement unit, but correlation by incident, node, or time must be modeled.
- Evaluating database outage frequency: incident or exposure interval is the appropriate unit.
- Evaluating node reliability: node or node-time, while accounting for nodes sharing infrastructure.
- Evaluating tenant impact: tenant or tenant-time, potentially stratified by size.

### 6.2. Adjusting for Clustered Data

If each incident generates an average of m requests with intracluster correlation rho, an approximate estimate of the design effect is:

Design effect = 1 + (m - 1) x rho.

Effective sample size can be estimated by dividing the raw observation count by the design effect. This is a simplified formula for relatively uniform cluster structures; real-world data may have varying cluster sizes and multiple levels of correlation.

For example, with 10,000 requests, an average of 1,000 requests per incident, and intracluster correlation rho = 0.02:

- Design effect = 1 + 999 x 0.02 = 20.98.
- Approximate effective sample size = 10,000 / 20.98, around 477.

The number 477 does not replace a full analysis, but it serves as a reminder that 10,000 requests across 10 incidents are not equivalent to 10,000 independent observations.

You can use cluster-robust standard errors, incident-level bootstrap, or hierarchical models when appropriate. When the number of clusters is very small, these methods also have limitations; clearly state uncertainty and avoid overly strong conclusions.

## 7. Choosing Denominators and Calculating Rates

A rate always has a numerator and a denominator. Both parts must share the same scope and window definition.

### 7.1. Request Error Rate

Request error rate = number of failed eligible requests / total number of eligible requests.

For example, with 250 failed requests out of 100,000 eligible requests:

250 / 100,000 = 0.25%.

You must explicitly specify:

- Are timeouts counted as errors?
- Are client-canceled requests counted?
- Are load-shedded requests included in the denominator?
- Are retries counted as separate requests or grouped into one business operation?
- Are internal health check requests included in the SLI?
- How are client, gateway, and server errors mapped to a single outcome?

### 7.2. Incident Rate by Exposure Time

When exposure varies, raw incident counts are insufficient for comparison. You can calculate:

Incident rate = number of incidents / total exposure time.

For example, 6 incidents in 3,000 service-hours equals 2 incidents per 1,000 service-hours.

Exposure can be service-hours, node-hours, region-months, or another unit suited to the question. If measuring per-node failures, node-hours may be more appropriate than total calendar time. If measuring service-wide outages, service-hours or service-days may make more sense.

Do not compare incident counts between two periods if one period has twice the operating time or many times more nodes without adjusting for exposure.

### 7.3. Time-Based Availability

Time-based availability = available time / eligible time.

Request-based availability = successful requests / eligible requests.

The two metrics can differ. A brief outage during peak hours may affect many requests but few minutes; a long outage during low-traffic hours may affect many minutes but few requests. Reports must clearly state which type of availability is used.

### 7.4. MTTR and Incident Duration

MTTR is commonly used to mean either mean time to repair or mean time to recovery depending on the organization. Clearly define:

- Does timing start when the incident occurs, when it is detected, or when it is acknowledged?
- Does timing end when mitigation takes effect, when the service meets its SLI, or when the entire backlog is drained?
- Are recurring incidents within the same wave considered one incident?

Mean duration can be dominated by a single very long incident. Report median, p90, or the duration distribution alongside the mean. For incidents still ongoing at the end of a period, duration is censored; do not treat the end of the reporting period as the recovery timestamp.

## 8. Choosing Inference Methods by Data Type

### 8.1. Request Error Rate: Binomial Model

If each unit is a request and the outcome is success/failure, you can start with a binomial model. The sample proportion is errors divided by total requests. Wilson confidence intervals are often more useful than simple normal approximations, especially when rates are small or error counts are low.

However, the basic binomial model assumes independent outcomes with equal probability. When requests cluster by incident, tenant, node, or time, you must adjust standard errors or use a model with dependence structure.

### 8.2. Incident Counts: Count and Poisson Models

When observing incident counts over an amount of exposure time, a Poisson model can be a starting point if events are rare, independent, and have a relatively stable average rate under defined conditions.

Rate = incident count / exposure.

If variability exceeds the Poisson assumption (overdispersion), you may need a negative binomial model, stratification by service type, or another method. If incidents tend to appear in clusters after a change, the independent events assumption no longer holds.

### 8.3. Duration and Time Between Incidents

Incident durations are often right-skewed: many short incidents and a few long ones. Median and percentiles describe the data better than a single mean.

If you care about time to the next incident or time to recovery, survival analysis can be useful. This method handles censored observations, such as incidents not yet recovered when the data window closes. Clearly record start time, end event, and censoring reason.

### 8.4. Availability by Time Window

Consecutive time windows are often correlated: a prolonged outage can mark many consecutive minutes as unavailable. Do not treat each minute as an independent observation when computing confidence intervals for availability.

You can use time-series analysis, block bootstrap, or models with temporal correlation. Block lengths and windows must fit the incident cycle. If you only need to report contractual SLIs, calculate the rate per the agreed definition and state clearly that it is an observed measurement, not necessarily statistical inference about all future periods.

## 9. Rare Events and Zero Observed Errors

Observing zero errors in a test run does not prove the error probability is zero. Given n independent trials with equal error probability and full detection capability, if no errors are seen, the approximate "3/n" rule gives the 95% upper bound for error probability.

For example:

| Independent requests | Observed errors | Approximate 95% upper bound |
|---:|---:|---:|
| 100 | 0 | 3% |
| 1,000 | 0 | 0.3% |
| 100,000 | 0 | 0.003% |

This is an illustration assuming independence and stable probability. If 100,000 requests all run in one hour on the same node without fault injection, the result does not prove the probability of rare system-wide outages. To evaluate incident frequency, sufficient exposure length and appropriate fault conditions are needed.

With 0 Poisson incidents over exposure T, the one-sided 95% upper bound on the rate is approximately 3/T. If there are 0 incidents in 2,000 service-hours, the approximate upper bound is 1.5 incidents per 1,000 service-hours. This result still depends on the assumptions of constant rate and independent events.

Another test-design question is how many trials are needed to achieve a desired probability of detecting at least one error. If the error probability per independent trial is p, the probability of seeing at least one error in n trials is:

P(detecting at least one error) = 1 - (1 - p)^n.

To choose n, you must specify the smallest p the test aims to detect and the desired detection probability. However, if trials are not independent or faults are not representative, this calculation will not reflect true detection capability.

## 10. Avoiding Bias When Selecting Units and Samples

### 10.1. Survivorship Bias

If you only analyze requests with complete responses, timed-out or disconnected requests may disappear from the dataset. Latency and success rate results will then appear better than reality.

Create records at request start time or use client-side measurement sources to capture incomplete requests. Specify how closed connections, timeouts, cancellations, and missing telemetry are classified.

### 10.2. Sampling Bias

Uniformly sampling a fraction of requests can miss rare errors, low-traffic tenants, or routes with traffic spikes. If sampling depends on the outcome (for example, retaining more error traces than success traces), the dataset is no longer a random sample for estimating error rates directly.

When sampling has unequal selection probabilities, store the sampling probability and apply appropriate weights if estimating population totals. If selection probabilities are unknown, do not use the sampled traces to compute system-wide request error rates.

### 10.3. Incident Survivorship and Incident Definition

If only human-acknowledged incidents are recorded, small or brief incidents may be missed. If an automated system creates a ticket for every alert, a single outage can become multiple incidents.

Define grouping rules by time, dependency, region, and symptom; store both raw alerts and merged incidents. When classification rules change, record the change timestamp to avoid directly comparing non-equivalent periods.

### 10.4. Time Windows and Traffic Mix

Comparing two versions across periods with different traffic mixes can lead to wrong conclusions. For example, a new version tested during off-peak hours with many cache-hit requests compared against an old version measured during peak hours with many write requests.

You can stratify by route, region, tenant, request type, and load level, or use A/B/concurrent comparison designs where possible. Report both overall results and results for key subgroups.

## 11. Process for Choosing the Observation Unit

**Step 1 — Write the decision question.** Do you need to know request failure probability, incident count, outage duration, availability, or business impact?

**Step 2 — Choose the estimand.** Clearly define numerator, denominator, exposure, time window, and inference scope.

**Step 3 — Choose the observation unit.** Request, transaction, incident, service-minute, node-hour, tenant, or another appropriate unit.

**Step 4 — Check the dependence structure.** Do requests share an incident? Do multiple nodes share storage? Are minutes part of the same outage?

**Step 5 — Determine the sampling method.** Full data or sampling? Stratify by route, region, tenant, or load level? Are selection probabilities recorded?

**Step 6 — Choose the analysis method.** Binomial proportion, exposure-based rate, duration distribution, survival analysis, hierarchical model, or time series.

**Step 7 — Check sensitivity and limitations.** Try different incident grouping rules, inspect the impact of missing data, and report independence assumptions.

**Step 8 — Interpret within scope.** State which request types, services, regions, loads, and time ranges the results apply to; do not generalize beyond the data.

## 12. Example: Evaluating a Reliability Improvement Change

An engineering team modifies the connection pool and retry policy. They want to know whether the change improves reliability. Simply reporting "error rate decreased" is insufficient because there can be three distinct effects:

1. Request error rate decreases.
2. Number of database incidents decreases.
3. Total unavailable time decreases.

Evaluation design:

- **Request-level:** compare error rate, p95/p99, and timeouts by route, region, and load level. Use the same eligible request definition and include incomplete requests.
- **Incident-level:** count incidents related to the connection pool or database per 1,000 service-hours; use the same grouping and severity rules across both periods.
- **Time-level:** compare unavailable minutes and availability across equivalent windows; flag prolonged outages and telemetry gaps.
- **Business-level:** reconcile failed, duplicated, or manually retried transactions.

Suppose before the change there were 4 incidents in 2,000 service-hours; after the change there were 3 incidents in 3,000 service-hours. The raw count dropped from 4 to 3, while the rate changed from 2 to 1 incident per 1,000 service-hours. This is an exposure-adjusted comparison. However, with only 7 incidents total, uncertainty remains large; you should not claim definitively that the change reduced the incident rate if the confidence interval is still wide or operating conditions differed.

Meanwhile, suppose the request error rate dropped from 0.40% to 0.25%, but p99 increased slightly. Retries may have turned some errors into eventual successes while extending latency. Report both error rate and latency, along with retry counts, indeterminate business operations, and dependency cost.

The three observation units provide complementary perspectives. They cannot replace one another and should not be combined into a single "reliability score" without a defined aggregation method.

## 13. Checklist for Statistical Reporting

| Item | Question to verify |
|---|---|
| Question | Is the target conclusion request error probability, incident frequency, duration, or availability? |
| Estimand | Is the quantity to be estimated clearly defined? |
| Unit | Request, transaction, incident, time interval, or exposure unit? |
| Numerator/denominator | Are scope, window, and eligibility conditions consistently defined? |
| Dependence | Are requests sharing an incident, node, or time window mistakenly treated as independent? |
| Exposure | Do both periods have the same duration, node count, or activity level? |
| Sampling | Are there biases, selection probabilities, or omitted groups? |
| Missing data | How are timeouts, canceled requests, and telemetry gaps classified? |
| Method | Do binomial, Poisson, survival, or time-series models fit the assumptions? |
| Uncertainty | Are confidence intervals, sample sizes, and assumption limits included? |
| Stratification | Do routes, tenants, regions, load levels, and versions differ? |
| Interpretation | Are conclusions generalized beyond the observed scope? |

## 14. Conclusion Template

**Question:** [metric or decision to evaluate].

**Observation unit:** [request, transaction, incident, service-minute, node-hour, or other unit].

**Sample definition:** [eligibility criteria, time window, numerator, denominator, and exposure].

**Data structure:** [clustering by incident, node, tenant, region, or time; independence assumptions].

**Method:** [proportion/rate/duration estimation, confidence intervals, and dependence handling].

**Results:** [estimates, uncertainty, observation counts, and key stratifications].

**Limitations:** [sampling, missing telemetry, low incident counts, insufficient window length, or non-equivalent conditions].

**Conclusion:** [what the data supports and what requires further evidence].

## 15. Key Takeaways

Requests answer questions about the outcome of individual calls; incidents answer questions about the count and characteristics of outage episodes; uptime answers questions about availability within a window. Each unit has its own denominator, assumptions, and limitations.

Before computing rates or confidence intervals, define the estimand, sampling method, and dependence structure. Many requests failing together during one outage are not multiple independent incidents; many consecutive minutes within the same outage are not independent time observations. A good report states the unit, denominator, exposure, missing-data handling, uncertainty, and scope of conclusion. Only then will SLI/SLO metrics and incident frequencies accurately reflect the reliability question being asked.
