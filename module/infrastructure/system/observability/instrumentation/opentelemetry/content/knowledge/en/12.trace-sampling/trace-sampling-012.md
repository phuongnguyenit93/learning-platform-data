# Sampling Bias and Limits of Frequency or Distribution Inference

Sampling traces reduces the volume of telemetry that must be transmitted and stored, but the retained trace set does not automatically represent all traffic. When a sampling policy prioritizes failing requests, slow requests, or specific service groups, the probability that a trace is retained depends on the very characteristic the operator wants to measure. Error rates or latency distributions computed directly over sampled traces can therefore differ substantially from the overall system.

To read numbers correctly, you must know the **sampling unit**, **selection probability**, **selection rule**, and **statistical question being asked**. Random sampling with uniform probability can support frequency and distribution estimates if the probability is known and selection is sufficiently independent. Tail sampling prioritizing errors or high latency is very useful for incident investigation, yet its dataset is generally unsuitable for directly computing overall error rates or latency percentiles for all traffic.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module and focuses on sampling bias and inference limits when sampling traces in Java/Spring Boot applications and the OpenTelemetry Collector. The goal is to know when a trace sample can represent the population, when adjustment weights are required, and when metrics or a separate measurement design must be used.

## 1. Population, Sample, and Sampling Unit

Before calculating anything, define three concepts:

- **Population:** the complete set of items the question aims to describe—for example, all checkout requests in one hour.
- **Sample:** the items retained by the sampling policy that have sufficient data for analysis.
- **Sampling unit:** the item selected or discarded. For trace sampling, the unit is usually the trace, not individual spans.

Suppose a service receives 100,000 requests in an hour. Each request creates one trace that may contain many spans. If the SDK or Collector retains 10,000 traces, the sample has 10,000 trace units. Do not treat each span inside those 10,000 traces as an independent observation of request rate: a multi-span trace still represents one workflow/request, while span counts vary with complexity and participating services.

```mermaid
flowchart TD
    A["Population: 100,000 requests / traces"] --> B["Sampling policy"]
    B --> C["Retained traces"]
    B --> D["Dropped traces"]
    C --> E["Observed dataset"]
    E --> F["Estimation / investigation"]
    D --> G["No trace details for analysis"]
```

A sample is meaningful only when you know which population generated it. If only one service has instrumentation enabled or only certain routes are sampled, the trace set may not represent all application requests. If a trace is missing spans in one service, that is a data completeness issue, distinct from a trace not being selected.

### 1.1 Distinguishing Investigative Questions from Estimation Questions

Two objectives are frequently mixed up:

| Objective | Question | Appropriate Data Type |
|---|---|---|
| Investigation (diagnostic) | Why did a specific request fail or run slowly? | Detailed traces, optionally prioritizing error/slow traces |
| Frequency estimation | What percentage of requests failed? | Metrics or probability sample with known selection probabilities |
| Distribution estimation | What are p50, p95, p99 latencies across all requests? | Histograms/metrics or representative sample that can be weighted |
| Finding rare cases | What unusual error patterns or paths exist? | Tail sampling, rule-based retention, logs, and alerts |
| Group comparison | Did the new version increase errors over the old version? | Stable grouped metrics; trace samples require proper design and weighting |

A policy that retains many error traces can be great for debugging, yet does not turn the percentage of errors among retained traces into the error rate of all requests. Before reading a dashboard, ask whether the dashboard describes the selected sample or estimates the population.

## 2. Uniform Sampling and Selection Probability

Suppose every trace in the population has the same retention probability `p`, and selection does not depend on the request's outcome. This is a uniform Bernoulli sampling model at the trace level.

For example, `p = 0.10` means each trace has a 10% probability of being kept. If the population has 100,000 traces and the sample is large enough, the expected observed trace count is around 10,000. The actual count may be higher or lower because sampling is probabilistic.

With uniform sampling, trace characteristics are not favored simply because they failed or were slow. This gives the sample a better ability to reflect the population distribution than outcome-driven selection policies.

### 2.1 Estimating Population Totals

If `n` traces are observed selected with independent, uniform probability `p`, a simple estimator for the total trace count is:

~~~text
N_hat = n / p
~~~

Example: 9,800 traces observed, configured sampling probability 0.10:

~~~text
N_hat = 9,800 / 0.10 = 98,000
~~~

The figure 98,000 is an estimate, not an exact count. When you need exact request counts or accurate error rates over a time window, use request counters/metrics from a measurement path not discarded by the same trace sampling.

### 2.2 Estimating Error Rates

If every trace has the same independent selection probability, the error rate in the sample can estimate the population error rate. For instance, out of 10,000 randomly selected traces, 120 traces have error status:

~~~text
r_hat = 120 / 10,000 = 1.2%
~~~

This estimate is valid only if:

- Every trace in the population has the same selection probability.
- Sampling does not depend on status, latency, or error-related attributes.
- The sample size is large enough for the desired precision.
- Traces are classified as errors consistently and data is not systematically missing.

If error traces have a 100% retention probability while successful traces have only 5%, the error rate among retained traces will be higher than the true error rate. Simple sample-proportion formulas cannot be applied to such a policy.

### 2.3 Random Error and Sample Size

Even a uniform random sample has sampling error. For an event rate `r_hat` estimated from `n` independent observations, the approximate standard error is:

~~~text
SE(r_hat) ~= sqrt(r_hat * (1 - r_hat) / n)
~~~

This formula is an approximation for sufficiently large samples and a simple Bernoulli model; when sampling without replacement from a finite population or using complex designs, apply appropriate adjustments.

For example, a 1% sample error rate across 1,000 traces gives a standard error of roughly 0.315 percentage points. Across 100,000 traces, the standard error is roughly 0.031 percentage points. Larger samples generally reduce random noise, yet cannot fix bias introduced by a flawed selection policy.

The approximation above assumes independent observations. If many traces come from the same tenant, customer, pod, or a shared incident burst, outcomes can be correlated by cluster. In that case, standard errors computed as independent traces may be too narrow; analyze by cluster or use variance estimators suited to the data structure.

## 3. How Does Sampling Bias Arise?

Sampling bias occurs when the selection mechanism gives some kinds of traces a higher probability of being observed than others. The retained set is no longer representative in the way required for the analytical question.

### 3.1 Outcome-Based Selection on Errors

If a policy keeps all error traces and only a fraction of successful traces, the observed error rate becomes inflated.

Population example:

| Group | Total Requests | Retention Probability | Expected Retained Traces |
|---|---:|---:|---:|
| Error | 100 | 100% | 100 |
| Success | 9,900 | 5% | 495 |
| Total | 10,000 | — | 595 |

The true error rate in the population is:

~~~text
100 / 10,000 = 1%
~~~

The expected error rate in the retained trace set is:

~~~text
100 / (100 + 495) ~= 16.8%
~~~

The 16.8% figure is useful for seeing errors inside the investigative dataset, but it is not the error rate of all requests. If a dashboard uses this tail-sampled set to report error rate without adjustment, operators may misjudge blast radius.

### 3.2 Latency-Based Selection

If you keep every trace above a latency threshold and only sample a fraction of fast traces, the latency distribution in the sample skews slow. Mean, p95, and p99 calculated directly on the sample will not represent the population.

Conversely, if a system keeps only fast traces to shed load or due to misconfiguration, the sample can make the system look faster than reality. The direction of bias depends on the selection rule; the key point is that retention probability is tied directly to the variable under analysis.

### 3.3 Selection by Service, Route, Tenant, or Time

If certain services or routes are sampled at higher rates, comparing raw trace counts across groups is unfair. One service having more traces may simply reflect a higher sampling probability. One tenant having fewer traces may be sampled lower rather than having less traffic.

Similarly, changing sampling ratios between peak and off-peak hours makes raw trace count time series non-comparable directly. Store sampling probability/effective policy per group and timestamp, or use metrics unaffected by the same sampling mechanism.

## 4. Head Sampling and Tail Sampling Introduce Different Biases

### 4.1 Head Sampling

Head sampling decides when the root span starts, before knowing whether the request will succeed or fail. For instance, a Trace ID–based sampler can keep a given ratio of traces. If IDs are appropriately distributed and the decision is effectively uniform random or pseudo-random, head sampling can produce a nearly uniform sample at the trace level.

Pros:

- Reduces data right at the SDK before export.
- Lowers network and Collector costs.
- Sampling decisions can propagate to downstream services via trace flags.
- Ratio policies are straightforward to operate when selection probabilities are clear.

Limitations:

- Does not foresee slow or failing traces.
- The retained set can miss rare cases.
- If sampling decisions vary unevenly by trace ID, tenant, or route, bias can appear.
- Services must honor the parent sampling decision so traces are not split into segments with conflicting policies.

Ratio-based head sampling does not guarantee every small time window hits the exact sample percentage; counts in small windows can fluctuate strongly.

Some samplers implement ratios by hashing the Trace ID and comparing against a threshold. This is a deterministic decision per ID rather than flipping a fresh coin on every request. If Trace IDs are sufficiently random and the hash distributes evenly, this mechanism can approximate a uniform probability sample over the population; preserve Trace IDs during propagation and do not interpret expected rates as exact proportions in small windows.

### 4.2 Tail Sampling

Tail sampling waits for the Collector to receive trace data before deciding whether to keep or drop. Policies can prioritize traces with error status, long duration, specific attributes, or certain operation types.

Pros:

- Can select based on final outcomes.
- Retains error and slow traces with high investigative value.
- Combines multiple conditions after seeing more spans of the trace.

Statistical limitations:

- Retention probability often depends on trace status, latency, and attributes.
- Error rates and latency distributions in the retained sample are usually biased.
- Deterministic policies can yield zero selection probability for some groups, making inference about those groups impossible from the sample.
- Adjusting requires knowing selection probabilities per group/trace and ensuring every group to be estimated has non-zero selection probability.

Tail sampling should be viewed as an investigative trace selection policy unless there is a formal statistical design with explicitly recorded selection probabilities.

### 4.3 Combining Head and Tail Sampling

You can use head sampling to cap trace volume leaving applications, then run tail sampling on the portion reaching the Collector to prioritize specific cases. However, the tail sampler cannot recover traces dropped by the head sampler.

Example: head sampling forwards only 10% of traces to the Collector; tail sampling keeps all error traces within that 10%. Error traces in the 90% dropped upstream are invisible to the tail sampler. Therefore, you cannot interpret the result as "captured all system errors."

## 5. Unequal Selection Probabilities and Adjustment Weights

When each group's selection probability differs yet is known, inverse-probability weighting (Horvitz–Thompson weighting) can estimate population totals.

For trace `i`, let:

- `I_i = 1` if trace is selected, otherwise 0.
- `pi_i` be the probability that trace is selected.
- `y_i` be the quantity to estimate, such as an indicator equal to 1 for an error trace or 0 for success.

The Horvitz–Thompson estimator for the population total is:

~~~text
Y_hat = sum(y_i / pi_i) for i in sample
~~~

To estimate an error rate, divide the estimated count of error traces by the estimated total trace count:

~~~text
r_hat = sum(y_i / pi_i) / sum(1 / pi_i), for i in sample
~~~

This is a ratio estimator. It is often helpful when selection probabilities vary by group, though precision and variance must be evaluated under the actual sampling design.

### 5.1 Example Adjusting an Error Rate

Suppose a system has two groups with known retention probabilities:

| Group | Retention Probability (pi) | Observed Traces | Observed Error Traces |
|---|---:|---:|---:|
| Group A | 10% | 100 | 10 |
| Group B | 50% | 100 | 5 |

The weight for A is `1 / 0.10 = 10`; for B it is `1 / 0.50 = 2`.

Estimated total traces:

~~~text
N_hat = 100 * 10 + 100 * 2 = 1,200
~~~

Estimated error traces:

~~~text
E_hat = 10 * 10 + 5 * 2 = 110
~~~

Estimated error rate:

~~~text
r_hat = 110 / 1,200 ~= 9.17%
~~~

If selection probabilities were ignored, the raw error rate in the sample would be `15 / 200 = 7.5%`. The discrepancy arises because Group A was sampled less frequently and has a higher error rate. Weighting brings selection probabilities into the calculation.

### 5.2 Conditions and Limits of Weighting

Weighting is useful only when:

- Selection probabilities `pi_i` or group probabilities are known accurately enough.
- Every group requiring inference has a positive selection probability.
- The population and sampling unit are clearly defined.
- Sampling metadata is stored alongside data or can be reconstructed.
- Sample size is large enough that weights do not inflate variance excessively.

If a group has a tiny selection probability, its inverse weight becomes huge. A few observations can dominate the result, causing high estimator variance. If `pi_i = 0`, the weight is undefined; the data contains zero information about that group and cannot be recovered by math alone.

If a tail policy retains only errors and traces slower than a threshold while dropping all normal traces, normal traces have zero selection probability. You cannot estimate overall error rates or latency from that sample without another data source or a changed sampling design.

## 6. Inferring Distributions and Latency Percentiles

### 6.1 Distributions in a Uniform Sample

If traces are sampled uniformly at random, the latency distribution of retained traces can estimate the population latency distribution, subject to sampling error. Ensure each trace is an observation unit matching the question. If you want latency distribution per request, each trace must represent exactly one request/workflow as defined.

Percentiles such as p50, p95, and p99 computed on a sample can fluctuate considerably when the sample is small, especially in the tail. A small random sample may lack enough extreme slow requests even when the population contains them.

### 6.2 Distributions in a Tail Sample

If a policy retains traces when latency exceeds 2 seconds, the p95 of the tail sample can be far higher than the p95 of all requests. This is not a bug in the percentile tool; it is the accurate result on an intentionally selected subset.

Similarly, if all error and slow traces are kept, mean latency in trace samples is no longer the mean across all requests. Do not label a dashboard "system p95 latency" if the query calculates percentiles from tail-sampled traces.

### 6.3 Weighted Distribution Estimation

If selection probability `pi_i` is known for each trace and all groups have `pi_i > 0`, a weighted cumulative distribution can be estimated:

~~~text
F_hat(t) = sum((1 / pi_i) * I(L_i <= t)) / sum(1 / pi_i)
           for i in sample
~~~

Where `L_i` is trace latency and `I(L_i <= t)` is 1 if latency does not exceed threshold `t`, otherwise 0. From this estimated distribution, corresponding percentiles can be derived.

This approach requires actual selection probabilities to be recorded. Tail sampling policies based on multiple interacting conditions, buffer limits, or load-dependent decisions can make `pi_i` hard to compute. Never assign a single blanket sampling rate to every trace if actual policies yield varying retention probabilities.

## 7. Why Do Trace Samples Not Replace Metrics?

Metrics are built to measure frequencies and distributions across massive event volumes. Traces provide detailed context for specific workflows. The two data types answer different questions.

| Question | Metrics | Traces |
|---|---|---|
| Total requests | Counter | Count traces only when sampling probability is known and design fits |
| Error rate | Error counter / request counter | Sample error rate can be biased if sampling depends on errors |
| p50/p95/p99 latency | Histogram/aggregation | Trace sample percentiles are representative only with proper sampling and weighting |
| Why a request was slow | Hard to pinpoint individual steps | Traces show spans and dependencies |
| Which service increased errors | Metrics grouped by service/status | Traces help inspect concrete examples and failure paths |
| Rare errors needing investigation | Alerts/metrics detect; trace samples provide detail | Tail sampling prioritizes keeping relevant traces |

A practical pattern uses metrics to measure request rate, error rate, and latency distribution, and uses traces to explain the causes of representative or anomalous requests. When backends support exemplars, metric observations can link to sample traces without using trace samples to recompute overall statistics.

### 7.1 Watch Out for Metric Attributes

Metrics can also become inaccurate if grouping attributes are inconsistent or cardinality is too high. Choose bounded labels such as service, route template, status class, and environment. Do not use request ID, user ID, or order ID as general metric dimensions.

Sampling traces does not automatically sample metrics at the same rate. The SDK metrics pipeline usually has its own readers and aggregations; the Collector also has separate processors for metrics. Verify policies per signal; never assume metric counts dropped just because trace sampling is enabled.

## 8. Sampling Probability and Metadata to Store

To explain or adjust results, operations teams must know how data was selected. Depending on the system, sampling probability or policy version can be stored as controlled attributes/metadata.

Information to track:

- Sampling policy name or version.
- Sampling stage: SDK/head, Collector/tail, or a later step.
- Retention probability applied to the corresponding trace group.
- Condition group: service, route, environment, status, latency band.
- Policy effective start and end timestamps.
- Whether traces had complete spans or missed spans in the pipeline.
- Operational limits such as decision wait, buffer pressure, or dropped telemetry.

Not every SDK or Collector automatically attaches a unified probability attribute per trace. If weighting is needed, the team must design how probability/policy metadata is stored and check whether it stays valid after subsequent filtering or sampling steps. Do not infer probability from a single global environment variable when the Collector applies multiple rules.

### 8.1 Policy Changes Over Time

Suppose a service retains 20% of traces in the first hour and drops to 5% in the next hour. Raw trace counts between the two hours cannot be compared as true traffic. If each trace's selection probability is known and sampling is uniform, corresponding weights can be used; if policies vary by group or outcome, sufficient metadata must be kept for adjustment.

Dashboards should display the sampling policy/rate over time or pull request counts from metrics. When rolling out a new policy, mark the change timestamp so trend analysis does not mistake a sampling change for a traffic change.

## 9. Tail Sampling in the OpenTelemetry Collector

The OpenTelemetry Collector can use the tail sampling processor to decide trace retention after receiving spans. A pipeline typically has receivers, processors, and exporters. Tail sampling must be able to group spans belonging to the same trace to make trace-level decisions.

Illustrative configuration example:

~~~yaml
processors:
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: retain-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: retain-slow
        type: latency
        latency:
          threshold_ms: 2000
      - name: baseline-probabilistic
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [tail_sampling, batch]
      exporters: [otlp]
~~~

This configuration illustrates only the concept and must be verified against components, processor ordering, Collector version, and schema in use. Tail sampling policies are usually combined per processor logic; you must understand how policies interact to know actual retention probabilities per group. If a trace satisfies an error or latency condition, its retention probability differs from a trace hitting only the baseline probabilistic policy.

### 9.1 Tail Samplers Need Complete Trace Data

The Collector must wait a period of time to receive related spans before deciding. If spans arrive later than `decision_wait` or are routed to another Collector, the sampler may see an incomplete trace. This affects both keep/drop decisions and trace completeness.

In distributed deployments:

- Route spans with the same Trace ID to the same tail-sampling instance or a suitable shared-state mechanism.
- Pick `decision_wait` based on latency and span transmission characteristics.
- Allocate sufficient memory for traces awaiting a decision.
- Monitor dropped spans, late spans, queue pressure, and export failures.
- Test policies under higher load, because memory limits can cause data drops before decisions are made.

If the Collector does not receive enough spans, tail sampling is no longer evaluating full traces as expected. This is a pipeline completeness issue, not merely a sampling rate issue.

### 9.2 Effective Probability with Multiple Policies

If error traces are kept by a status policy, slow traces by a latency policy, and normal traces pass through a probabilistic policy, selection probability depends on condition group. You cannot call the entire output set a "5% sample" simply because there is a 5% probabilistic policy.

Analyze policy combination logic. For example, traces matching the error policy may be kept at 100%, while normal traces are kept at 5%. The overall fraction of traces retained also depends on the share of error traces in the population and other rules. Hence, one rule's sample percentage is not necessarily the final selection probability for all traces.

## 10. Example Reading a Dashboard Without Misinterpreting

Suppose a trace explorer dashboard shows:

- 500 traces retained in a window.
- 100 traces with status ERROR.
- 150 traces exceeding 2 seconds.
- Remaining traces kept by a baseline policy.

You cannot conclude the system error rate is 20% simply via `100 / 500`, because policies prioritized keeping error traces. Nor can you conclude 30% of requests take longer than 2 seconds if policies retained every trace above that threshold.

Accurate interpretations:

- "Among retained traces, 100 traces had errors" is a descriptive statistic of the sample.
- "The error rate across all requests is 20%" is a population inference requiring an appropriate sampling design.
- "Tail policies keep error and slow traces for investigation" describes the policy goal.
- "Error rate from metric counters is 1.4%" may be a more appropriate population metric if counters are collected fully and not dropped by the same sampling policy.

When building dashboards or reports, state the data source and denominator explicitly. Distinguish "retained trace count," "requests measured by metrics," and "weighted population estimate."

## 11. Checklist for Choosing a Sampling Policy by Objective

| Objective | Approach | Can Frequency/Distribution Be Inferred Directly? |
|---|---|---|
| Cut cost while keeping representative sample | Uniform head sampling, known probability | Can estimate with sampling error and proper assumptions |
| Keep error traces for debugging | Tail sampling by status | Do not use sample error ratio directly as overall error rate |
| Keep slow traces | Tail sampling by latency | Do not use sample percentiles directly as overall latency percentiles |
| Compare services with different sample rates | Store per-group probability and weight | Possible if probabilities are positive, known, and data suffices |
| Measure operational request and error rates | Metrics counters/histograms | Usually better suited than trace samples |
| Investigate a specific request | Retained detailed trace | Yes, for that request; not population-representative |

Before deploying, answer:

1. Is the sampling unit a trace, a span, or another event type?
2. Which requests and time window constitute the target population?
3. What retention probability does each trace have?
4. Does probability depend on status, latency, service, route, or tenant?
5. Does any group have a selection probability of 0?
6. Does the policy change over time or with system load?
7. Does the dashboard describe the sample or estimate the population?
8. Which metrics should come from metrics instead of trace samples?

## 12. Common Misinterpretations

| Wrong Conclusion | Why It Is Wrong | Accurate Interpretation |
|---|---|---|
| "20% of retained traces failed, so error rate is 20%" | Policy may prioritize keeping error traces | This is the error proportion in the sample; use metrics or valid weighting for population |
| "p95 of trace sample is system p95" | Tail policy may prioritize slow traces | Label percentiles as sample-scoped; use histograms or representative samples |
| "5% sampling means every group has a 5% probability" | Multiple policies may keep some groups at 100% | Compute final probability per group and rule |
| "Tail sampling saw every error" | Head sampling or pipeline loss may drop traces before Collector | Conclude only about traces the Collector actually received |
| "More traces means traffic increased" | Sampling rate or policy may have changed | Cross-check request metrics and policy versions |
| "Any tail sample can be weighted" | Groups with 0 selection probability cannot be adjusted | Ensure positive probability for all groups needing inference or use another data source |
| "More spans means more requests" | Different traces can vary greatly in span count | Use proper trace/request units; do not count spans instead of requests |

## 13. Workflow for Evaluating Inference Validity from Trace Samples

When given a number from a trace backend, proceed step by step:

1. Identify whether the unit of observation is trace or span.
2. Identify the population the number is meant to represent.
3. Check the head/tail sampling policies active at that time.
4. Identify selection probabilities by group and check if any group has probability 0.
5. Verify traces have complete spans or lost spans in SDK, Collector, or exporter.
6. If sampling is uniform, use suitable estimators and report sampling error.
7. If probabilities vary yet are known, consider inverse-probability weighting and assess variance.
8. If policies select by outcome or probabilities are unknown, describe only the sample and do not infer population rates/distributions.
9. Cross-check error rate, request rate, and latency distribution against metrics.
10. Document data source, sampling policy, time window, and assumptions in reports.

Trace sampling is a tool to control cost and keep detail valuable for investigation. It supports frequency or distribution inference only when the sampling design, selection probabilities, and observation units match the question. Uniform head sampling with a known probability can yield representative samples; tail sampling prioritizing errors or latency intentionally creates biased samples. Use traces to explain specific requests, use metrics to measure populations, and adjust trace samples with weights only when selection probabilities are known, positive across all analyzed groups, and reliably recorded.
