# Distinguishing SLI, SLO, and Service Quality Objectives

An operations team may report that CPU is only at 35%, all containers are running, and no host is disconnected. At the same time, users still cannot complete checkout because the application returns an error at the confirmation step.

To evaluate service quality, observability data must be connected to the outcome users expect. **An SLI is the measurement of quality; an SLO sets the target quality level to achieve over a time window.** Quality objectives start from the experience to protect, and are then specified into measurable, verifiable conditions.

In Datadog, you can use metrics or monitor states to track SLOs. Logs, APM traces, RUM, and synthetic checks help explain what caused quality to change. This lesson focuses on the meaning of these concepts and how to write a clear enough definition before configuring the tool.

After this lesson, you can:

- Distinguish a quality need, an SLI, an observed SLI result, and an SLO.
- Write a "good" condition along with the scope of counted events.
- Explain why request-based ratios, time-based ratios, and monitor states can differ.
- Map objectives to Datadog's three SLO types.
- Read SLO and error budget results to discuss operational priorities.

Service names, metrics, tags, and numbers in this lesson are self-constructed examples, not default targets that every system must adopt.

## 1. Separating Needs, Measurements, and Objectives

### 1.1. A Quality Need Describes the Desired Outcome

A Checkout service user might expect:

> When I submit a valid order request, I receive an accurate result, fast enough, without having to retry multiple times due to system errors.

This statement expresses a meaningful need to the user, but lacks many details needed for calculation:

- Which requests count as "valid"?
- What condition determines "accurate"?
- How much time is "fast enough"?
- Is it measured at the browser, the gateway, or the application?
- Over how many requests and what time window is it evaluated?

A directional quality goal like "Checkout must be reliable" is a starting point. It needs to be turned into an operational specification so that teams interpret a single number in the same way.

### 1.2. An SLI Defines How to Measure One Aspect of Quality

SLI, short for Service Level Indicator, is a quantitative measure of an aspect of service quality. SLO, Service Level Objective, sets a target for an SLI over a time window. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/).

Example SLI for request handling capability:

```text
Success SLI
  = number of valid requests handled successfully
    / total number of counted valid requests
```

This is the measurement definition. If 30 days of data show 999,400 good requests out of 1,000,000 counted requests, the observed result is 99.94%.

Distinguish three ways of speaking:

| Phrasing | Meaning |
| --- | --- |
| "Ratio of successful valid requests" | Name and nature of the SLI |
| "The SLI over the past 30 days is 99.94%" | Observed result from data |
| "The SLI must reach at least 99.9% over the past 30 days" | The SLO being set |

In conversation, the term "SLI" may be used for both the measurement and its current value. When writing documentation, specify whether you are referring to the definition or the result.

### 1.3. An SLO Needs Both an Achievement Level and an Evaluation Window

Example:

> Over the past 30 days, at least 99.9% of valid Checkout requests in production must be handled successfully, measured at the gateway according to the service's good-event definition.

The SLO above has:

- Service and environment.
- Set of counted requests.
- Referenced success condition.
- Target level of 99.9%.
- Rolling 30-day window.
- Measurement point at the gateway.

The number "99.9%" alone does not tell you what you are measuring. A phrase like "responds under 800 ms" also does not specify how many requests must meet it or over what duration it is evaluated.

### 1.4. SLA Is a Related Concept with a Different Role

An SLA is a service level agreement with expectations and consequences when unmet. SLOs can be used for internal management even when there is no customer-facing SLA. [Google SRE: Service Level Objectives](https://sre.google/sre-book/service-level-objectives/).

In this lesson's example:

```text
Need:
  users can complete an order request.

SLI:
  ratio of valid Checkout requests handled successfully.

Internal SLO:
  at least 99.9% over the past 30 days.

SLA if the organization has an agreement:
  must be read according to its own scope, measurement method, and terms.
```

Do not infer customer obligations directly from an SLO just created in Datadog. Stakeholders must agree on the scope and how that objective is used.

## 2. Choosing Which Quality Aspects to Protect

### 2.1. Service Quality Has Multiple Dimensions

Indicators should reflect what users care about. For an API, response time and availability are often important; for a pipeline, data freshness may matter more than the response time of a single endpoint. [Google SRE: Service Level Objectives](https://sre.google/sre-book/service-level-objectives/).

The examples below illustrate how to turn a need into a measurement question:

| Need | Possible Proposed SLI | What Needs Clarification |
| --- | --- | --- |
| Call API successfully | Ratio of valid requests receiving a successful result | How are error codes and business errors classified? |
| Not wait too long | Ratio of requests with duration below threshold | Where is it measured, and are fast-failing requests counted? |
| View up-to-date data | Ratio of reads receiving fresh data | "Fresh" relative to which timestamp? |
| Receive accurate results | Ratio of results passing correctness checks | Is there a reliable source of truth for verification? |
| Jobs run on time | Ratio of jobs completing before the deadline | Where is the total number of jobs that must run determined? |

A success SLI does not cover all of these dimensions. An API that returns success in 20 seconds may still cause users to abandon the flow.

### 2.2. Distinguishing Outcome Indicators from Cause Indicators

CPU, memory, queue depth, and connection counts are important operational data. However, their relationship to quality needs interpretation.

Self-constructed examples:

```text
CPU rises to 85%, but Checkout remains fast and successful:
  may be a signal to investigate capacity.

CPU is normal, but Checkout fails at 3%:
  user quality is already affected.

Queue grows, but jobs still finish before the deadline:
  may be an early warning.

Queue is small, but many jobs are dropped:
  queue length does not fully reflect processing quality.
```

You can build a dedicated objective for an internal infrastructure service if another team directly consumes that service. The key is identifying the user and the outcome to deliver, rather than assuming every metric is a user-facing SLI.

### 2.3. Starting with a Meaningful Journey

For a shopping application:

```mermaid
flowchart LR
    A[User submits order] --> B[Gateway receives request]
    B --> C[Checkout processes]
    C --> D[Payment confirms]
    D --> E[Order saved]
    E --> F[User sees result]
```

A measurement at Checkout may miss failures before the gateway or rendering errors in the browser. A synthetic test may run the right journey but only represent a few locations and test data.

Therefore, mark the start and end points of measurement on the diagram. This helps interpret:

> Which segment of the journey does the SLO reflect quality for?

You can have one objective for the Checkout API and another for the entire journey. Both objectives need distinct names and scopes so readers do not mistake the API result for whole-application quality.

## 3. Writing an SLI Specification Before Writing Queries

### 3.1. Separating What to Measure from How Data Is Collected

An SLI can be separated into its outcome specification and its measurement implementation. The same desired outcome may be observed via server logs, probes, or client-side data; each approach has different coverage. [Google SRE Workbook: Implementing SLOs](https://sre.google/workbook/implementing-slos/).

For Checkout:

```text
Specification:
  valid order requests are handled successfully.

Initial implementation:
  count final results at the gateway for route POST /checkout.

Known limitations:
  does not yet reflect requests that fail to reach the gateway;
  does not yet prove the UI displayed the result correctly.
```

Recording limitations helps the team use the data appropriately. It also indicates when RUM, Synthetic tests, or business data need to be added for broader visibility.

### 3.2. Defining the Set of Counted Events

Let the set of valid events be `E`. Each event must be classified as good or bad by a clear rule:

```text
E = G union B
G intersection B = empty

G: good events.
B: bad events.
E: all events counted within scope.
```

For a ratio-based SLI:

```text
SLI = G / (G + B)
SLI% = 100 × G / (G + B)
```

An essential condition is that the numerator and denominator refer to the same event population, the same scope, and the same time.

Example scope:

```text
Service: checkout-api
Environment: prod
Route: POST /checkout
Traffic: real user requests
Point of measurement: gateway, when final result is available
Counting unit: each request measured once at the gateway
```

If one source counts each internal retry as a separate event while the other counts each user action, the division can produce a number that is hard to interpret.

### 3.3. Classifying Good Events by Service Semantics

An example table must be agreed upon with the Checkout owner:

| Hypothetical Case | Proposed Classification for Success SLI | Reason |
| --- | --- | --- |
| Order created successfully | Good | System completed the desired outcome |
| User sends invalid payload, rejected by rule | Outside counted set in example | Does not belong to defined valid requests |
| Dependency timeout causes valid request to fail | Bad | User did not receive the required service |
| Application returns HTTP 200 but body indicates system error | Bad | HTTP code alone is insufficient to confirm success |
| Synthetic health check probe request | Outside counted set in example | Not part of selected user traffic |
| User rejected due to legitimate out-of-stock rule | Needs separate rule | May be a correct system outcome |

These choices are definitions for the scenario, not universal rules for all HTTP 4xx or 200 responses.

An exclusion rule needs justification. If every hard-to-handle error is excluded from the denominator, the SLI may look better while reflecting actual quality less.

### 3.4. Latency Specifications Need Their Own Good Threshold

A latency SLI can be:

```text
Counted set:
  valid Checkout requests within the agreed scope.

Good event:
  duration from gateway receipt to final response < 800 ms.

Bad event:
  remaining requests in the counted set.
```

Here, `800 ms` is the threshold classifying each event. If the SLO is "99% of requests under 800 ms over 30 days", then `99%` is the target level for the ratio of good events.

The two numbers serve two roles:

| Value | Role |
| --- | --- |
| 800 ms | Good/bad boundary for a single event |
| 99% | Ratio to achieve within the SLO window |
| 30 days | Data period used for evaluation |

A request that fails very quickly can still meet the latency threshold. If you want "successful and fast", you need to define a combined condition or keep two separate SLIs and interpret them together.

## 4. Calculating SLIs and Reading Objectives with an Example

### 4.1. Success Ratio

Over the past 30 days, suppose there are:

```text
Counted valid requests: 1,000,000
Good:                     999,400
Bad:                          600

Success SLI
  = 999,400 / 1,000,000
  = 0.9994
  = 99.94%
```

If the SLO is at least 99.9%, this result meets the objective in the window under review.

That does not mean no users were affected. There are 600 requests classified as bad. The team still needs to know where they are concentrated and whether they show recurring patterns.

### 4.2. Fast Request Ratio

Still on the set of 1,000,000 requests, suppose:

```text
Duration < 800 ms:   985,000
Remaining requests:   15,000

Latency SLI
  = 985,000 / 1,000,000
  = 98.5%
```

If the latency SLO is at least 99%, this objective is not met. A service can meet its success SLO while missing its latency SLO.

The results table should keep two rows:

| Objective | Observed Result | Target Level | Interpretation |
| --- | --- | --- | --- |
| Success | 99.94% | 99.9% | Met within window |
| Faster than 800 ms | 98.5% | 99% | Missed within window |

Do not average 99.94% and 98.5% to create an "overall quality" score. The two ratios measure different conditions.

### 4.3. Combining Success and Fast Requires Joint Data

Suppose a small sample consists of:

| Event Type | Count |
| --- | --- |
| Successful and fast | 960 |
| Successful but slow | 25 |
| Failed but fast | 10 |
| Failed and slow | 5 |
| Total | 1,000 |

From this sample:

```text
Success SLI = (960 + 25) / 1,000 = 98.5%
Fast SLI    = (960 + 10) / 1,000 = 97%
Both successful and fast SLI
            = 960 / 1,000 = 96%
```

Do not multiply the first two ratios and assume that is the combined ratio. You need to know how the conditions co-occur on the same events.

The example also shows the value of a clear specification: a number labeled "Good Checkout" can have three different calculations if the team has not agreed on the condition.

## 5. Request Ratios and Time Ratios Are Two Different Measurements

### 5.1. Request Ratios Are Weighted by Event Count

A metric-based SLO computes the ratio of total good events to total counted events. [Datadog Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/).

Suppose two regions have the following data:

| Region | Total Requests | Good | SLI |
| --- | --- | --- | --- |
| A | 900,000 | 899,100 | 99.9% |
| B | 100,000 | 99,000 | 99% |
| Combined | 1,000,000 | 998,100 | 99.81% |

Aggregation method:

```text
(899,100 + 99,000) / (900,000 + 100,000)
  = 99.81%
```

The arithmetic mean of the two ratios is:

```text
(99.9% + 99%) / 2 = 99.45%
```

The two results differ because region A has more requests. To compute the overall request ratio, sum the event counts first and then divide.

The combined result of 99.81% may meet a 99.8% target while users in B experience lower quality. Therefore, checking breakdowns remains important even when the overall target is met.

### 5.2. Time Ratios Evaluate Time Intervals

A time-based measurement might ask:

> For what percentage of time did the service's quality condition meet the requirement?

A self-constructed example has four intervals of equal length:

| Interval | Time Condition Good? | Good Requests | Total Requests |
| --- | --- | --- | --- |
| 1 | Yes | 900 | 900 |
| 2 | Yes | 50 | 50 |
| 3 | Yes | 40 | 40 |
| 4 | No | 0 | 10 |

Assuming all intervals have sufficient data:

```text
Good interval ratio = 3 / 4 = 75%
Good request ratio = 990 / 1,000 = 99%
```

There is no mathematical contradiction. One measurement weights each interval equally; the other weights each request equally.

Do not arbitrarily convert 1% failed requests into a number of minutes of downtime. Such a conversion requires traffic and measurement model assumptions that the example above does not satisfy.

### 5.3. Window Percentiles and Event Ratios Must Also Be Distinguished

A question about a percentile:

```text
Is the p95 latency of each one-minute interval less than 800 ms?
```

A question about event counts:

```text
Over 30 days, what percentage of requests had latency less than 800 ms?
```

The two questions use different aggregations. You must preserve the metric name, interval length, and aggregation method when interpreting results.

If a dashboard displays per-minute p95, do not read the percentage of minutes meeting the condition as the percentage of requests meeting the condition without checking the definition.

## 6. Writing an Actionable Quality Objective

### 6.1. Service SLO Specification Template

A specification can start from the following template:

```yaml
name: checkout-success
purpose: protect the ability to process valid order requests
users: users placing orders
service: checkout-api
environment: prod
measurement_point: gateway
eligible_events: valid POST /checkout requests within the agreed scope
good_event: has a final outcome classified as successful
bad_event: remaining events in the counted set
target_percent: 99.9
window: past 30 days
owner: Checkout team
known_limits: does not yet cover errors before gateway or client rendering errors
review_trigger: changes to user journey, instrumentation, or success definition
```

This is a human-readable documentation template, not a configuration file or Datadog API payload.

The name `checkout-success` is chosen to reflect a success measurement. If the objective measures "success within 800 ms", the name and definition must be changed accordingly to avoid misleading readers.

### 6.2. From a Vague Statement to a Measurable Statement

| Initial Statement | Missing Information | More Concrete Phrasing in Example |
| --- | --- | --- |
| "The API must be fast" | Which API, what threshold, what ratio? | At least 99% of valid Checkout requests under 800 ms over the past 30 days |
| "System must be 99.9% available" | Measuring requests or time, which measurement point? | At least 99.9% of valid requests succeed, measured at the gateway |
| "Pipeline must not be late" | Deadline and job set | At least 99% of batches must finish before the defined deadline over 30 days |
| "All data must be fresh" | Freshness mark, reading target | At least 99% of reads in scope receive data updated within the past 5 minutes |

The thresholds in the table only illustrate structure. Choosing real thresholds requires understanding user needs and operational limits.

### 6.3. Choosing Objectives with Consumers of the Results

Selecting an SLO requires agreement between those who understand product needs and those responsible for maintaining the system. A useful objective must support prioritization decisions while remaining sustainable without relying on frequent heroic effort. [Google SRE Workbook: Implementing SLOs](https://sre.google/workbook/implementing-slos/).

For Checkout, a discussion can be structured around these questions:

- At what error or latency level do users start experiencing noticeable impact?
- Does the objective cover peak hours and key user groups?
- Does current data accurately measure that experience?
- To raise the target from 99.9% to 99.99%, what changes are needed?
- When quality drops, who has authority to prioritize stability work?
- When should the definition be reviewed because the journey or need changed?

Setting a higher target may require greater redundancy, automated recovery, and testing. The decision should tie to user benefit rather than simply picking a number with more nines.

### 6.4. Do Not Let Today's Result Automatically Become Tomorrow's Target

Historical data helps understand system capability. However, seeing one week at 99.99% is not enough to commit every future window to that level.

Example:

```text
Week A:
  low traffic, no major changes.

Week B:
  high traffic, many dependencies, and a data migration.

Question:
  is Week A's data representative of the conditions the objective must protect?
```

An initial objective can be revisited as more data arrives. When changing it, document the reason and scope of impact so readers do not unknowingly compare two periods under two different definitions.

## 7. Understanding Evaluation Windows and Observation Timing

### 7.1. A Rolling Window Is Not a Closed Period

A 30-day rolling window at time `t` evaluates data from `t - 30 days` to `t`. One hour later, both the start and end of the window shift together.

Example:

```text
At 10:00:
  evaluates the 30 days ending at 10:00.

At 11:00:
  evaluates the 30 days ending at 11:00.
```

An old incident can age out of the window over time. Meanwhile, new traffic and new errors continue entering. Thus, SLI changes are not solely caused by the service's current state.

### 7.2. Calendar Periods Are a Different Reporting Question

"November" is typically a fixed calendar period. "Past 30 days" is a continuously moving window. The two windows can have different numbers of days and different event sets.

When reporting a value:

```text
Success SLI: 99.94%
Scope: checkout-api / prod
Window: past 30 days
Snapshot time: record timestamp and timezone
Source: defined gateway measurement
```

If the product team looks at monthly reports while operations looks at rolling windows, document both views clearly. Discrepancies in figures should be explained by the data interval before suspecting the calculation.

Datadog lets you configure rolling SLO windows of 7, 30, or 90 days. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/).

### 7.3. Long Windows Can Mask an Ongoing Incident

For example, the 30-day SLI may remain high because most earlier requests were good. Yet the past 10 minutes might be failing severely.

Therefore, when viewing an SLO, place it alongside near-real-time signals:

- Recent error rate and latency.
- Traffic volume to understand the denominator.
- Affected regions or journeys.
- Active monitors and notifications.
- Recent deployments or dependency changes.

SLOs help evaluate quality over an agreed window. Incident detection and response processes still need short-term data for timely action.

## 8. Mapping to Datadog's Three SLO Types

### 8.1. Choose the Measurement Model Before Choosing the SLO Type

Datadog has three types: Metric-based, Monitor-based, and Time Slice SLOs. They differ in how the good portion is defined and aggregated. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

| Type | Model Question | Source of Good Definition |
| --- | --- | --- |
| Metric-based | How many good events in the counted set? | Suitable count, rate, or distribution |
| Monitor-based | How much time did the monitor show good behavior? | Underlying monitor status |
| Time Slice | How many intervals met the metric condition? | Condition on each time slice |

Do not pick a type merely because a monitor already exists or a metric is easy to find. Check whether that type's result answers the right quality question.

### 8.2. Metric-Based SLOs for Event-Based Measurement

When creating a metric-based SLO today, Datadog uses two parts, **Good events** and **Bad events**, and calculates Good / (Good + Bad). Total-events query definitions belong to the legacy approach; suitable metric types include COUNT, RATE, or percentile-enabled DISTRIBUTION. [Datadog Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/).

For the Checkout example, you can design a custom COUNT metric:

```text
Metric: lab.checkout.requests

Scope tags:
  env:prod
  service:checkout-api

Classification tag:
  sli_result:good
  or
  sli_result:bad
```

The counting unit is one request measured at the gateway, after the final outcome has been classified.

Conceptual recording example:

```text
when a request in the counted set completes:
    if it meets the success definition:
        emit one count unit with sli_result:good
    else:
        emit one count unit with sli_result:bad
```

This is instrumentation pseudocode, not a specific Datadog SDK call.

The selections in the editor need the same metric, the same scope, and two non-overlapping classification sets. If Good counts production while Bad also counts staging, the result reflects two different populations.

### 8.3. Monitor-Based SLOs Depend on How the Monitor Defines Status

A monitor-based SLO uses the time the monitor exhibits good behavior. WARN is counted as OK; missing data handling depends on the underlying monitor. Muting a monitor does not by itself alter the SLO calculation. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

For instance, a monitor might only transition to ALERT when the error rate stays continuously high across an evaluation window. An SLO built on that monitor will reflect the state history produced by that configuration.

What to record in documentation:

```text
Source monitor:
  clear ID and name.

Meaning of good status:
  based on the monitor's query, threshold, and options.

Limitation:
  this SLO describes time by monitor status,
  not automatically the ratio of successful requests.
```

If you change a monitor's threshold or missing-data handling, review the impact on the SLO's meaning. A change intended to reduce alert noise can alter the quality measurement.

### 8.4. Time Slice SLOs Evaluate Conditions per Slice

A Time Slice SLO divides a data series into 1- or 5-minute slices, evaluates a condition on each slice, and calculates uptime. It does not require an underlying monitor; missing data is currently counted as uptime. [Datadog Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/).

Design example:

```text
Good slice condition:
  p95 latency < 800 ms.

Slice length:
  1 minute.

SLO:
  at least 99% of slices meet the condition in the selected window.
```

This is an objective about the percentage of slices meeting the p95 condition, not a statement that 99% of total requests had latency under 800 ms.

If data is missing in some slices, examine telemetry completeness before interpreting the result as a good user experience.

### 8.5. Do Not Arbitrarily Average Groups

Metric-based SLOs aggregate by event count. For Time Slice with groups, overall uptime requires every group to be up in that slice. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

Self-constructed example for two groups:

```text
There are 10 slices of equal length.
Group A fails at slice 2.
Group B fails at slice 8.
All other slices pass.

A: 9/10 good slices = 90%.
B: 9/10 good slices = 90%.
Overall under the condition that all groups are good together:
  8/10 good slices = 80%.
```

The 80% result means something different from the 90% average of the two groups. Before using an overall SLO for reporting, understand the aggregation rules of the chosen type.

## 9. Data Determines the Meaning of the Number

### 9.1. Missing Data Does Not Prove the Service Is Good

According to Datadog's comparison table, metric-based SLOs ignore missing data in calculations; monitor-based SLOs depend on the monitor; Time Slice SLOs count missing data as uptime. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

Hypothetical example:

```text
22:00–22:10:
  customers send requests, but a telemetry source stops reporting.

Result:
  you cannot conclude all requests were good merely because no bad events appeared.
```

When an SLI unexpectedly jumps to 100%, check event volume alongside the ratio. Quality may have improved; or part of the data may simply be disappearing.

A tracking table should place side by side:

| Quantity | Purpose of Reading |
| --- | --- |
| Good events | Number of outcomes classified as good |
| Bad events | Number of outcomes classified as bad |
| Good + Bad | Is the actual observed set large enough? |
| Reference traffic | Are there signs that some requests were not recorded? |
| SLI | Ratio over the recorded set |

When the denominator is zero, do not write `0/0 = 100%`. Determine the zero-event state and how the tool handles it.

### 9.2. The Same Tag Does Not Guarantee the Same Measurement

Suppose Good is counted at the gateway, while Bad is counted from the application after a series of retries. Both have `service:checkout-api`, yet the counting unit may not be the same.

Before dividing, check:

- Do they share the same start and end points for an event?
- Is a retry counted as a new event or part of the original event?
- Do environment, route, and region filters correspond?
- Are there periods when one source is active and the other is not?
- Are errors before the application observed?

These questions validate the measurement; they do not require storing every per-request attribute in metrics.

### 9.3. Separating Measurement Data from Investigation Data

A reasonable design for the example could be:

```text
Count metric:
  compute total good/bad for the SLI.

Logs:
  find error patterns and related messages.

APM traces:
  identify slow dependencies or processing spans.

RUM and synthetic checks:
  add user-journey perspective.
```

If an investigation data source only records a subset of events, verify its coverage before treating it as the entire SLO denominator.

There is no need to turn every investigation attribute into a metric tag. First select dimensions that genuinely serve the SLO scope, such as environment, service, and region. Per-request identifiers belong in systems suited for investigation.

### 9.4. Consistency Must Be Maintained Across Changes

Suppose the old version classified "HTTP 200 with business error" as Good, while the new version classifies part of those as Bad. The SLI may drop even though the system did not fail more.

When changing rules:

```text
Document:
  old definition;
  new definition;
  reason for change;
  effective timestamp;
  how to interpret data spanning that boundary.
```

This helps the team explain fluctuations accurately and avoid adjusting targets just to turn the result green again.

## 10. Error Budget Is the Tolerance Derived from the SLO

### 10.1. Target Level Determines the Allowed Bad Ratio

An error budget is the imperfect quality margin accepted under the objective. For a good target ratio `T`, the allowed bad portion is `1 - T`. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/).

Example:

```text
T = 99.9% = 0.999
Allowed bad portion = 1 - 0.999 = 0.001 = 0.1%
```

Out of 1,000,000 counted requests in the example:

```text
Bad event budget
  = 1,000,000 × 0.001
  = 1,000 requests
```

With 600 observed bad requests:

```text
Used = 600 / 1,000 = 60% of budget
Remaining = 40% of budget
```

"40% budget remaining" does not mean 40% of requests are allowed to fail. In the example, the remainder corresponds to 400 requests relative to the one million considered.

### 10.2. Results Can Exceed the Budget

With a 99% latency SLO over 1,000,000 requests:

```text
Budget for latency-failing requests
  = 1,000,000 × 1%
  = 10,000

Actually failed:
  15,000

Used:
  15,000 / 10,000 = 150%

Budget remaining:
  -50%
```

A negative number expresses consumption beyond the allowed portion. It is not a negative good-request ratio.

An equivalent ratio-based calculation:

```text
Remaining budget %
  = 100 × (SLI - Target) / (100 - Target)
```

In this formula, SLI and Target both use the 0–100 scale. With `98.5` and `99`, the result is `-50%`. Do not mix `0.985` with `99` in the same calculation.

### 10.3. Request Budget Is Not a Fixed Allowance for Any Future

In a rolling window, both counted events and bad events can change. "400 requests remaining" at the example calculation time is not a right to cause exactly 400 more errors regardless of subsequent traffic and time.

When making decisions, read the budget together with:

- The window in use.
- Recent error generation rate.
- Current traffic.
- Scope affected.
- Risk-reduction capability of upcoming changes.

Error budget or burn-rate alerts are the next implementation step. First, you need a meaningful SLI and an agreed target.

### 10.4. Why 100% Does Not Create a Useful Operational Budget

A 100% SLO creates a zero error budget and causes division-by-zero issues in Datadog SLO alert evaluation. When using error budgets, the target must be less than 100%. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/).

The goal of "no critical data errors" can still be a product requirement controlled by multiple safeguards. However, entering 100% into an SLO field should not be treated as completing reliability design.

A useful objective must help the team decide on investments and responses, with clear metrics and clear owners.

## 11. SLOs, Monitors, and KPIs Serve Different Questions

### 11.1. Monitors Help Identify Conditions Requiring Response

Example:

```text
Monitor:
  error rate increases abnormally in the recent period.

SLO:
  at least 99.9% of valid requests succeed over 30 days.

Observed SLI:
  99.94% in that window.
```

A monitor can fire an alert while the 30-day SLO is still met. This can signal a new incident that needs handling before its cumulative impact grows larger.

Conversely, a monitor returning to OK does not remove earlier bad requests from the window. The SLO may still miss its target even after the incident has been mitigated.

### 11.2. Business KPIs Can Change for Many Reasons

Purchase completion rate is important information. It can drop due to system errors, pricing, out-of-stock items, UI changes, or campaigns bringing in a different user cohort.

Therefore, when using a business metric to evaluate reliability, separate service outcomes from factors outside service delivery.

In the example:

```text
Checkout API processes properly:
  part of technical quality.

Users decide to buy:
  also depends on many product and business conditions.
```

Placing these datasets side by side aids investigation. Calling every conversion rate a reliability SLI without analyzing scope makes interpretation harder.

### 11.3. SLOs Do Not Replace Data Safety and Correctness Requirements

An overall objective can still be met while a small group is severely affected. If a type of error requires immediate action under product requirements, maintain the corresponding detection and handling processes.

For instance, a rare duplicate-order bug may account for a tiny percentage yet still require high priority. An aggregate number cannot by itself determine the impact severity of every error class.

## 12. Practice from Specification to Configuration

### 12.1. Pick an Initial Objective

Use this scenario:

```text
Service: checkout-api
Environment: prod
Users: users submitting valid order requests
Measurement: final result at the gateway
SLI: Good / (Good + Bad)
SLO: at least 99.9% over the past 30 days
```

Write a classification table of at least six cases, including success, timeout, fast failure, valid business outcome, and synthetic/test traffic. If a case lacks a rule, note it as an item to align on before measuring.

### 12.2. Verify with Small Numbers Before Configuring

Use the illustrative dataset:

```text
Total counted events: 10,000
Good:                  9,980
Bad:                      20
```

Calculate:

```text
SLI = 9,980 / 10,000 = 99.8%

Target = 99.9%
Budget = 10,000 × 0.1% = 10 bad events

Actual 20 bad events:
  200% budget used;
  -100% budget remaining.
```

The goal of this exercise is to check the meaning of each quantity. With low request volume, just a few bad events can shift the result substantially.

### 12.3. Map into Datadog

If a count metric with sufficient coverage and proper classification exists:

1. Open Service Level Objectives.
2. Choose to create an SLO by Count.
3. Fill in Good events and Bad events with the same service scope.
4. Choose the target and window matching the specification.
5. Give it a name that clearly states what is being measured.
6. Record the owner, measurement limitations, and investigation links.
7. Inspect the Good, Bad counts, and ratio before using the result for decisions.

If you want to track a quality condition over time, compare Time Slice with Monitor-based before configuring. Choose based on the measurement model, rather than switching types just to find one that returns a higher number.

In practice exercises, only create resources in an authorized environment and with understood data sources. You can complete the design portion without needing to create real resources.

### 12.4. Read a Quality Report with Sufficient Context

A short record might read:

```text
SLO: Checkout success
Definition: valid requests handled successfully at the gateway
Scope: checkout-api / prod
Window: past 30 days, record observation timestamp
Result: 99.94%
Target: 99.9%
Good / Bad: 999,400 / 600
Remaining budget: 40%
Limitations: does not cover pre-gateway errors or display errors
Group to examine further: region with the lowest ratio
Action: investigate recurring error sources, correlate with recent changes
```

Someone who did not participate in configuring it should still understand which part of the service the number describes and which decision it informs.

## 13. Common Misconceptions

| Misconception | Correct Interpretation in Example |
| --- | --- |
| "An SLI is the number we want to achieve" | An SLI is the measurement; an SLO sets the level to achieve |
| "99.9% is enough to define an SLO" | Events, scope, good condition, and window are required |
| "800 ms is the SLO" | That may be the classification threshold; ratio and time are still needed |
| "HTTP 200 is always Good" | Must check what the outcome means for the service |
| "One minute of errors equals a fixed failed request ratio" | Depends on traffic and the measurement model |
| "Averaging ratios always gives the overall ratio" | For events, aggregate Good and total before dividing |
| "A green SLO means there is no current incident" | A long window may not yet fully reflect new errors |
| "Monitor back to OK means the SLO has fully recovered" | Old bad events may still remain inside the window |
| "Seeing no Bad means everything is good" | Must verify data completeness |
| "40% budget remaining means 40% of traffic can fail" | It is the remaining portion of the allowed bad margin |
| "Choosing a higher SLO is always better" | Must weigh user benefit against maintenance cost |
| "One overall SLO covers every error type" | Scope and measurement conditions always have limits |

When reviewing an SLO, read in this order: **user and outcome to protect → event scope → good condition → measurement source → target → window → action**. This sequence brings metrics, logs, and traces into a concrete conversation about service quality and operational ownership.
