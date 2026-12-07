# Multi-Query Formulas and Computing Error Rates with the Right Denominator

A metric showing error count alone is not enough to describe impact. Ten errors out of one million requests differs from ten errors out of twenty requests. Formulas combining multiple queries put quantities into a shared context, yet the result is only meaningful when numerator, denominator, units, and scope align.

Error rate is an important example because it is easy to get wrong in many ways: dividing errors by successful requests, mixing environments, averaging rates across groups with different traffic, or treating missing data as zero errors.

This lesson designs formulas in Datadog from the source contract to queries, group by, and evaluation windows. Application metrics are illustrative; use the actual names and definitions in your environment.

## 1. A Formula Is an Operation on Datasets

In dashboards or query capabilities supporting formulas, you can label queries like `a`, `b`, and use expressions:

```text
a + b
a / b
100 * b / a
```

Before computing, you must know what each variable is:

| Property | Question |
| --- | --- |
| Quantity | Requests, errors, bytes, duration, or capacity? |
| Type/unit | Count, rate, gauge, seconds, or percent? |
| Scope | Which service, environment, region, version? |
| Grouping | Which group by dimensions exist? |
| Time | Do window, rollup, and data latency match? |
| Input set | Is there sampling, filtering, or incomplete sources? |

Valid syntax does not automatically guarantee the operation makes sense. Dividing production errors by traffic that includes tests produces an arithmetic ratio, not a production error rate.

## 2. Defining Error Rate Before Querying

A common definition:

```text
error_ratio = failed_requests / all_requests_in_the_same_population
error_percent = 100 × error_ratio
```

In this lesson, assume the source emits a counter named `shop.http.requests` for each completed request according to the service contract, with finite outcomes:

```text
outcome:success
outcome:error
```

A completed request recorded as an error belongs to both the total set and the error set. Error classification, including which timeouts or special cases count, must be specified by the source contract.

### 2.1. The Denominator Must Include the Numerator

With 90 successful requests and 10 error requests:

```text
Error rate = 10 / (90 + 10) = 10%
```

If you divide errors by successes:

```text
10 / 90 ≈ 11.11%
```

That is the ratio of errors to successes, not the error rate over all requests. When errors outnumber successes, this ratio can exceed 100% while the calculation still executes.

Do not fix it by capping the axis at 100%. Fix the denominator definition if the goal is error rate.

### 2.2. Observation Units Must Match

One request can generate multiple dependency calls or multiple error logs. Do not take errors from all child spans divided by incoming requests and call the result the failed request rate.

Pairs to distinguish:

- Failed requests / total requests.
- Failed attempts / total attempts.
- Failed jobs / jobs with a contractual outcome.
- Error logs / all logs in the selected set.

Each pair can be useful, yet each answers a different question.

## 3. Designing Two Queries from the Same Source

If `shop.http.requests` is a counting metric with appropriate count/rate semantics, you can define:

```text
a = sum:shop.http.requests{env:prod,service:checkout-api}.as_count()

b = sum:shop.http.requests{env:prod,service:checkout-api,outcome:error}.as_count()
```

Percentage formula:

```text
100 * b / a
```

`a` is the total set; `b` only adds the error condition. Service, environment, and the remaining conditions keep the same meaning.

The metric name must exist and every outcome must be included in the total set by definition. Do not mechanically apply `.as_count()` to a gauge snapshot or an unconverted cumulative total.

### 3.1. Why Is a Single Source Advantageous?

A counter tagged by outcome helps keep the same measurement point, unit, cadence, and pipeline. The numerator is a subset of the denominator along a clear dimension.

You still need to verify that the source does not double-emit or drop outcomes. Using the same metric name does not automatically prove application logic is correct, but it reduces discrepancies between two independent pipelines.

### 3.2. If Using Two Differently Named Metrics

You may have `shop.http.errors` and `shop.http.requests`. Then you must confirm they share the same:

- Request boundaries.
- Completion milestone or counting timestamp.
- Scope definition, including health checks or internal traffic.
- Sampling mechanism and completeness.
- Tags and source identity.
- Count/rate units and reset handling.

An error metric from logs and total requests from a different integration should not be combined merely because both mention the service.

## 4. Scope Must Match Across All Necessary Dimensions

A simple comparison table:

| Dimension | Total query | Error query | Requirement |
| --- | --- | --- | --- |
| Service | `checkout-api` | `checkout-api` | Same service unit |
| Env | `prod` | `prod` | Same environment |
| Region | Same scope | Same scope | Do not mix part with whole |
| Version | Same group if analyzing version | Same group | Do not divide new-version errors by all-version traffic |
| Source/type | Per contract | Per contract | Same population and unit |
| Time | Same matching range | Same matching range | Do not divide two different periods unintentionally |

### Example of a Masked Version

A new version has 10 requests, 5 of which are errors. The entire service has 1,000 requests in the same interval.

```text
New version errors / all-service traffic = 5 / 1000 = 0.5%

New version errors / new-version traffic = 5 / 10 = 50%
```

The two ratios serve different purposes. If the question is the health of the new version, a service-wide denominator masks the error level that group actually experiences.

## 5. Group By: Pairing Corresponding Groups

If you want the rate by region, both queries should group appropriately in the same way:

```text
a = sum:shop.http.requests{env:prod,service:checkout-api} by {region}.as_count()

b = sum:shop.http.requests{env:prod,service:checkout-api,outcome:error} by {region}.as_count()

formula = 100 * b / a
```

You need to verify how the engine pairs series by group in the capability you are using. Do not assume this is an arbitrary SQL join with every join mode.

### 5.1. Avoid Per-Region Numerator, Whole-Service Denominator

If `b` has multiple regions while `a` has only one service-wide total, how they combine may be handled or displayed differently depending on formula capabilities. It is not yet the per-region error rate as intended.

Design both sides' grouping at the same level, then verify the result against hand-calculable data.

### 5.2. Do Not Group the Denominator by Outcome If You Want Total Across All Outcomes

If the denominator is also split into separate success/error groups, it is no longer the total requests of the region/service for the original question.

An error result divided by the error group itself can approach 100% even when the real error rate is low. Inspect the output groups of each query, not just the metric name string.

### 5.3. Missing Groups Can Make Results Missing

A region with traffic that does not emit an `outcome:error` series during an interval can behave differently from a region with a 0 error count depending on how the source/query represents it.

Check how count data, alignment, and missing series are handled. Do not assign 0 to every missing case without proving the error collection path is still working.

## 6. Average of Rates Does Not Equal Rate of the Combined Set

Suppose two sources:

| Source | Requests | Errors | Error rate |
| --- | --- | --- | --- |
| A | 1,000 | 10 | 1% |
| B | 10 | 5 | 50% |

Unweighted average:

```text
(1% + 50%) / 2 = 25.5%
```

Rate across all requests:

```text
(10 + 5) / (1000 + 10) ≈ 1.49%
```

The question "how likely is a request in the combined set to fail?" needs the second number. The question "what is the average error rate of the two sources with equal weight?" is a different question.

### Rule of Thumb

If you want the service-wide error rate, aggregate error counts and request counts over the same scope before dividing according to the right semantics. Do not average a pre-computed percentage metric from each instance without proper weighting.

Request-weighted averaging can combine rates under complete data conditions, yet keeping numerator/denominator is usually easier to verify.

## 7. Time Windows Also Create a Weighting Problem

Not only hosts have different traffic. Minutes within the same window can also differ in volume.

| Interval | Requests | Errors | Rate |
| --- | --- | --- | --- |
| Minute 1 | 10 | 1 | 10% |
| Minute 2 | 990 | 9 | About 0.91% |

The average of the two rates is about 5.45%. The rate across both minutes is:

```text
(1 + 9) / (10 + 990) = 1%
```

Therefore, "average of the error rate line in the window" and "total errors divided by total requests of the window" are not the same calculation.

### 7.1. Determine the Widget's Quantity

A timeseries can compute the ratio per bucket. A query value or monitor can aggregate over the entire window by its own rules.

Know whether the result is:

- Ratio at each point in time.
- Average of ratios.
- Ratio from total counts over the whole window.
- Maximum value of per-bucket ratios.

Name widgets and set thresholds according to the exact quantity; avoid using one label "5-minute error rate" for different calculations without explanation.

### 7.2. The as_count Evaluation Path in Metric Monitors

Datadog has an evaluation path for monitor formulas using `.as_count()` under supported semantics, where time aggregation is performed before the corresponding arithmetic operation. This matches the intent of total errors divided by total requests in the window when using valid counts and sum aggregation.

An illustrative monitor expression for the ratio, not yet multiplied by 100:

```text
sum(last_5m):sum:shop.http.requests{env:prod,service:checkout-api,outcome:error}.as_count() / sum:shop.http.requests{env:prod,service:checkout-api}.as_count() > 0.05
```

The threshold `0.05` corresponds to 5% for this ratio formula. The example is not a threshold to use for every service.

Confirm that the query is supported by the actual monitor type and inspect evaluated values using test data. Do not infer from a differently configured dashboard line that the monitor certainly computes the same quantity.

### 7.3. Do Not Swap as_count/as_rate Just to Match Expectations

These transformations relate to data type, time representation, and evaluation behavior. Choose based on the metric contract and the question, then verify with a known set of numbers.

Do not use a function to hide a source emitting the wrong type or mismatched numerator/denominator populations.

## 8. Formula Units and Thresholds

If `b` and `a` are both compatible request counts or rates, `b/a` is dimensionless and in ratio form under the right model.

```text
b/a = 0.02
100*b/a = 2%
```

Thresholds must correspond:

| Formula | Threshold representing 5% |
| --- | --- |
| `b/a` | `0.05` |
| `100*b/a` | `5` |

A percent display label in the UI should not be assumed to automatically multiply/divide values in every context. Check display formatting and actual computed numbers.

Units must also be preserved in other formulas. Dividing bytes by requests gives bytes/request; dividing total duration by request count can give average duration if both sides share the same population and window. Adding milliseconds to percentages has no operational meaning.

## 9. Zero Denominator, Low Traffic, and Missing Data

### 9.1. No Requests Differs from Zero-Error Requests

With 100 requests and 0 errors, the true rate over the population is 0%. With 0 requests, the division 0/0 does not carry the same meaning.

Choose a clear handling rule: insufficient data, a no-traffic state, or another suitable policy. Do not silently turn every 0 denominator into a healthy rate.

### 9.2. Missing Data Needs Collection Path Verification

If the total metric loses data while errors still have points, the formula may be empty or abnormal. If errors lose data, an arbitrary zero fill can hide a collection failure.

Only use fill/alignment mechanisms when you understand the metric type, source, and function behavior in the product you are using. A fill function does not reconstruct an entire series that never existed or prove the source is still active.

You may need separate signals for traffic, heartbeats, or pipeline health to distinguish "no errors" from "no data".

### 9.3. Low Traffic Makes Ratios Volatile

One error out of one request is 100%. That may matter, yet it also has different statistical properties from a thousand errors out of a thousand requests.

A monitor may need to inspect ratio, error count, and minimum volume together according to real impact. How conditions are combined depends on monitor capabilities.

Do not set the minimum traffic condition so high that all alerts disappear. A low-volume yet critical service may still need action on rare errors.

## 10. Do the Input Sets Represent the Same Population?

### 10.1. Logs and Spans Can Be Incomplete

A numerator from error logs can have multiple lines per request. A denominator from retained spans can undergo different sampling. Combining two such sources can yield a rate unrepresentative of real traffic.

If generating metrics from logs/spans, identify where data is captured, sampling points, and selection rules. Ingested, indexed, and total traffic sets are not always the same.

### 10.2. Error-Biased Sampling Can Inflate Rates

If successes are only partially retained while errors are kept in full, the rate in the retained set will be higher than the all-traffic rate if computed from raw counts.

Do not multiply back by a single uniform factor when selection mechanisms differ across groups. Use statistical sources or weighting mechanisms appropriate to the question.

### 10.3. Retries Need the Right Unit

If one request has two failed attempts and then succeeds, the failed attempt rate differs from the final failed request rate. When building metrics, document the milestone and outcome classification.

Do not use a formula to resolve an ambiguous source contract. Fix the definition or separate the metrics.

## 11. Check Invariants Before Trusting Results

For an error rate over a population with a matching denominator, you can check:

```text
error_count >= 0
request_count >= 0
error_count <= request_count
```

When there is traffic and complete data per contract:

```text
0 <= error_ratio <= 1
```

If it exceeds 100%, do not cap it at 100%. Look for:

- Errors counted multiple times.
- Numerator and denominator differing in scope or time.
- One side being a rate and the other a count.
- Mishandled resets or metric types.
- Mismatched group by.
- Inconsistent sampling or missing data.

Invariants help catch semantically wrong data, but do not replace source verification. A ratio between 0 and 100% can still be wrong if both sides are skewed together.

## 12. Workflow for Building a Verifiable Formula

```mermaid
flowchart LR
    Q[Question and observation unit] --> P[Which subset of denominator is numerator?]
    P --> S[Align scope, time, and inputs]
    S --> G[Align group by]
    G --> F[Choose formula with consistent units]
    F --> Z[Design zero/no-data/low-traffic]
    Z --> T[Verify with known numbers]
    T --> M[Dashboard or monitor]
```

### Step 1: Write the Question

Example: "Rate of checkout requests ending in error in production, over all requests with an outcome in the window."

### Step 2: Check the Source Contract

Where does the metric count, how many times can each request emit, and do outcomes cover the total set?

### Step 3: Write Each Query Separately

Open `a` and `b` before adding the formula. Check values, groups, and windows. If individual queries are not clearly understood, a formula makes diagnosis harder.

### Step 4: Add Division and Display Unit

Confirm ratio or percent. Name widgets and thresholds accordingly.

### Step 5: Check Time and Groups

Use traffic-skewed data across two groups or two intervals to distinguish ratio of sums from average of ratios.

### Step 6: Check Missing/Zero Traffic

Confirm how the formula and monitor react, and know which signal confirms the pipeline is still healthy.

### Step 7: Verify Notification Path If Any

A correct monitor value does not prove the responsible person received the notification. Use test destinations per authorized procedure.

## 13. Minimum Test Case Suite

| Scenario | Expectation or item to confirm |
| --- | --- |
| 100 requests, 2 errors | 2% on the corresponding meaningful set |
| 100 requests, 0 errors | 0% when source proved complete data and zero representation fits |
| 0 requests | Designed no-traffic behavior, not assumed to be 0 errors on traffic |
| Two sources 1,000/10 requests | Combined rate by sums, not unweighted average |
| New-version errors, all-version total | Detect wrong denominator for the new-version question |
| Numerator missing one region | Check groups and missing data rather than silently treating as 0 |
| Multiple error logs per request | Do not use raw log count as failed requests when contract disallows |
| Late-arriving data | Check whether evaluation window/delay fits |

Expectations must be cross-checked against the source contract and pipeline. A known test logic set can still lose data in transit; record verified boundaries.

## 14. Common Mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Dividing errors by successes | Denominator is not total set | Use errors/total in the same unit |
| Different filters between two queries | Ratio not over same population | Compare scopes excluding error condition |
| Grouping at different levels | Groups no longer correspond as intended | Align groups and test output |
| Grouping denominator by outcome too | Can divide errors by error group itself | Keep total of all necessary outcomes |
| Averaging rates | Ignores differing traffic | Sum numerators/sum denominators when that is the question |
| Confusing ratio with percent | Threshold off by factor of 100 | Check values and formatting |
| Filling 0 for all missing data | Creates false healthy signal | Design no-data based on source |
| Applying formula on misunderstood sampled data | Skewed rate | Identify input set and statistical mechanism |
| Assuming dashboard and monitor compute the same thing | Alerts differ from expectation | Check window, rollup, and evaluation path |
| Capping axis to hide values >100% | Bad data persists | Check invariants and source |

## 15. Practice Exercise: Building an Error Rate Formula

In a lab environment or with authorized data:

1. Write the question and definition of a failed request.
2. Select numerator and denominator sharing the same contract.
3. Open each query separately, verify scope and units.
4. Create the ratio formula then percent formula, verifying the factor of 100.
5. Split by region or service with matching group by on both sides.
6. Use a traffic-skewed scenario to prove how values aggregate.
7. Compare per-bucket ratio with the ratio from whole-window sums.
8. If creating a monitor, confirm the evaluation path along with thresholds and low-traffic/no-data behavior.
9. Check the invariant that errors do not exceed total per contract.
10. Document source data, queries, formula, limits, and owner.

The lesson is complete when the learner can explain every component of the denominator and why it fits the question. Multi-query formulas in Datadog become trustworthy when datasets share units, scope, and time interpretation, and are verified by hand-calculable cases.