# Error Rate Alerts with `as_count()` and Proper Aggregation Order

When you want to alert on "more than 5% of requests failing over 5 minutes," the quantity to compute is typically **total error requests divided by total requests over the same window and scope**. Averaging each individual minute's error rate can yield a very different result, especially when traffic fluctuates.

In Datadog, `as_count()` is not merely a display label. When used inside monitor arithmetic, it engages a dedicated evaluation path with a different aggregation order. This lesson explains how to use it for request-based ratios, read queries, and verify results. All illustrative metrics, services, thresholds, and figures are hypothetical; this lesson does not create monitors or send real notifications.

## 1. Define What Is Being Measured Before Writing Division

Suppose you need to measure the failed checkout request ratio in a window W:

```text
E_W = number of error requests in scope during W.
N_W = total number of requests in the same scope during W.

Error ratio R_W = E_W / N_W, when N_W > 0.
Error percentage = 100 × R_W.
```

Under this definition, error requests are a subset of total requests. Numerator and denominator must refer to the same unit: same request type, environment, service, resource if any, counting method, and event timestamp.

Questions to align on:

- Are we counting every retry attempt or the business transaction after all retries?
- Are error requests classified by HTTP status, exception, timeout, or business outcome?
- Can one request be recorded as an error multiple times?
- Are total requests recorded at start or at completion?
- Which requests are excluded from both numerator and denominator, such as health checks?

For instance, a checkout retrying three times before succeeding might have three attempts yet only one final business outcome. If the numerator counts per-attempt errors while the denominator counts final transactions, the division does not mean the intended request error rate.

An easily verifiable collection contract is: every completed request increments total requests once; if that request is classified as an error, increment the error metric once as well, with matching tags. Real systems may use other designs, yet the relationship between both sources must be explainable.

### 1.1. Denominator Is Total Requests, Not Only Successful Requests

If you have a success metric S and error metric E that cleanly partition all relevant requests without overlap:

```text
Total requests = S + E.
Error ratio = E / (S + E).
```

`E / S` measures errors relative to successes, not error rate over total requests. When S is tiny, it can exceed 100% even if each request only failed once. Before tuning thresholds, verify the denominator matches the whole population to protect.

## 2. Why Averaging Per-Interval Rates Can Miss the Goal

Suppose five minutes have these **per-minute counts**, for the same service and classification:

| Minute | Error requests E | Total requests N | Minute error rate |
|---|---:|---:|---:|
| 1 | 1 | 10 | 10% |
| 2 | 1 | 10 | 10% |
| 3 | 1 | 10 | 10% |
| 4 | 1 | 10 | 10% |
| 5 | 1 | 1,000 | 0.1% |

This illustrative table uses request counts per interval, not raw RATE values submitted to Datadog.

### 2.1. Total Errors Divided by Total Requests

```text
Total errors = 1 + 1 + 1 + 1 + 1 = 5.
Total requests = 10 + 10 + 10 + 10 + 1,000 = 1,040.

R = 5 / 1,040 ≈ 0.00480769 ≈ 0.4808%.
```

This answers: across 1,040 requests in the full window, 5 requests failed.

### 2.2. Average of Five Rates

```text
(10% + 10% + 10% + 10% + 0.1%) / 5 = 8.02%.
```

This weights every minute equally, even though the final minute had a hundred times more requests than each earlier minute. It answers a different question: what is the average of the per-minute rates?

With a 5% threshold, the two calculations lead to opposite alert decisions. Both formulas can be valid for clearly defined objectives, yet are not interchangeable when the requirement is the rate over total window requests.

### 2.3. Sum of Rates Differs Even Further

```text
10% + 10% + 10% + 10% + 0.1% = 40.1%.
```

This is not a full-window error rate. Summing interval percentages depends on the number of intervals and how data is bucketed. Changing rollup alters the number of terms summed without changing actual requests.

An equivalent way to write the full-window rate is a traffic-weighted average:

```text
R_W = Σ [(N_i / ΣN_i) × (E_i / N_i)]
    = ΣE_i / ΣN_i.
```

This identity applies only across valid intervals and denominators in the set. It clarifies that weighting must come from requests, not simply from points plotted on a graph.

## 3. Datadog's Two Evaluation Paths

Datadog documentation distinguishes the standard evaluation path from the `as_count()` path. In division examples, the standard path computes the ratio first and then aggregates; the `as_count` path aggregates components first and then divides. Monitors containing at least one `as_count()` modifier use this dedicated evaluation path. [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

Model to read the meaning:

```text
Standard path, e.g. with time sum:
Σ (E_i / N_i)

as_count path for window-wide ratio:
(Σ E_i) / (Σ N_i)
```

Switching time aggregation to `average` on the standard path yields an average of computed ratios rather than turning into a request-weighted rate. Thus, merely changing `sum` to `avg` on a division expression may not fix the target metric.

With `as_count()`, Datadog instructs using `sum` time aggregation for this case; other methods cannot be swapped in arbitrarily. [Supported Aggregations with as_count](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

The intended order can be visualized as:

```mermaid
flowchart LR
    E[Error request count metric] --> ES[Sum errors in W and scope]
    N[Total request count metric] --> NS[Sum requests in same W and scope]
    ES --> D[Divide total errors by total requests]
    NS --> D
    D --> R[Ratio 0 to 1 when definition is valid]
    R --> A[Compare against threshold on same scale]
```

This diagram illustrates the calculation goal, not a substitute for checking metric types, buckets, missing data, or modifiers in real queries.

## 4. COUNT, RATE, and `as_count` Do Not Mean a Cumulative Counter

In Datadog, COUNT represents occurrences within an interval; RATE represents occurrences normalized per second. Some submission methods map client types to Datadog types differently, so inspect actual metric metadata. [Metric Types](https://docs.datadoghq.com/metrics/types/)

For example, do not see a name ending in `.count` or `.total` and assume every displayed value can be summed. A metric could be:

- Event count per interval.
- Event rate per second.
- A gauge capturing a current snapshot.
- A cumulative counter whose pipeline must handle deltas and resets.

Summing snapshots of a cumulative counter counts the same events repeatedly. `as_count()` cannot fix a broken source contract or unaddressed counter resets.

For valid COUNT/RATE metrics, `as_count()` represents counts per rollup interval and affects aggregation; `as_rate()` represents per-second rates. These modifiers also disable interpolation for relevant types. [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/)

### 4.1. Use the Same Representation for Numerator and Denominator

If the numerator is errors per interval while the denominator is requests/second, the division unit is no longer a request error ratio. A numeric result looking small or large does not prove units match.

Here, both metrics are queried with `.as_count()` and share interval-count semantics. Do not mix count on one side and rate on the other just because two lines look similar on a dashboard.

Also do not multiply by seconds manually when `.as_count()` already handles count representation for an eligible source. Converting units requires knowing type and sampling interval, never applying a time factor twice.

### 4.2. A Gauge Does Not Become a Request Counter Just by Adding a Modifier

A gauge of "running workers" is not total requests; a gauge of "current error rate" does not contain request counts needed as weights. Adding `.as_count()` does not recover lost raw counts.

If you only have pre-aggregated rates, computing a window-wide request rate requires finding corresponding request totals or collecting proper counts at the source. Do not assume summing gauge percentages equals total errors.
## 5. Reading a Complete Error-Rate Query

Suppose a learning environment already has two suitable counting metrics:

```text
learning.checkout.errors   — number of checkout requests classified as errors.
learning.checkout.requests — total completed checkout requests.
```

Both share the same request definition, recording timestamp, and needed tags. Each request contributes once to total, and at most once to errors. Instance sources count non-overlapping requests.

Illustrative monitor query for the full scope:

```text
sum(last_5m):sum:learning.checkout.errors{env:prod,service:checkout-api}.as_count() / sum:learning.checkout.requests{env:prod,service:checkout-api}.as_count() > 0.05
```

Reading each piece:

| Component | Meaning in example |
|---|---|
| `env:prod,service:checkout-api` | Selects the same scope in both metrics |
| `sum:` before metric name | Sums matching source series within scope |
| `.as_count()` on each branch | Uses proper count representation for components |
| `sum(last_5m)` | Time aggregation over 5 minutes along the `as_count` path |
| `/` operator | Divides aggregated total errors by aggregated total requests |
| `> 0.05` | Compares fractional ratio against 5% |

This is an illustrative query, not a complete API payload. Both metric names are invented for the lesson and do not automatically exist in your account.

### 5.1. Do Not Confuse the Two `sum` Operations

`sum:` aggregates across series, such as multiple instances. `sum(last_5m)` aggregates over time. Both must match data semantics.

For example, if two collectors read the same shared source total, summing them double-counts. Conversely, if each instance reports its own slice of requests, summing produces the service total.

`as_count()` does not detect duplicate counting across sources. If both numerator and denominator get doubled, the ratio might still look right in some windows, yet request volume for traffic gates will be wrong. If only one branch duplicates, the ratio breaks too.

### 5.2. Keep 0–1 and 0–100 Scales Consistent

`E / N` directly produces a fraction. For instance, 20 errors over 1,000 requests is 0.02, corresponding to 2%.

| Formula expression | Example value | 5% threshold on same scale |
|---|---:|---:|
| `E/N` | 0.02 | 0.05 |
| `100 × E/N` | 2 | 5 |

If you choose a formula multiplying by 100 in the editor, update the threshold to match. Do not merely change display unit labels and assume the numeric calculation was multiplied by 100. Inspect actual numeric outputs and saved threshold values.

The 0.05 threshold in the example is not a universal recommendation for all services. Alert levels must reflect impact, service objectives, and measurement reliability.

### 5.3. Use Available `errors` and `total`, or `errors` and `success`

If sources provide `errors` and `requests` (already including errors), use `E/N`. Do not add `E` to a denominator `N` that is already total, or error requests get double-counted in the denominator.

If only `failed` and `success` exist, `E/(E+S)` fits when both categories partition the exact target request set without overlap. Datadog shows a regional monitor example using `as_count()` branches in this pattern. [Error Rate from Failed and Success](https://docs.datadoghq.com/monitors/guide/non_static_thresholds/)

Place parentheses explicitly:

```text
E / (E + S)
```

Do not write `E / E + S` and expect the same meaning. Also verify where outcomes like `cancelled` or `rejected` get classified; if excluded from the population, document the business requirement.

## 6. Aggregating by Group: Sum Counts First, Not Ratios

If you want separate alerts per region, keep the same `group by` in both numerator and denominator:

```text
sum(last_5m):sum:learning.checkout.errors{env:prod,service:checkout-api} by {region}.as_count() / sum:learning.checkout.requests{env:prod,service:checkout-api} by {region}.as_count() > 0.05
```

Modifiers sit after `by {region}` per grouped query syntax. [Grouped Queries and as_count](https://docs.datadoghq.com/dashboards/guide/query-to-the-graph/)

This means each region gets a ratio based on that region's own requests. It differs from the service-wide ratio across all regions combined.

### 6.1. Host Aggregation Example

Within the same window:

| Host | Errors | Total requests | Ratio |
|---|---:|---:|---:|
| host-a | 2 | 10 | 20% |
| host-b | 0 | 990 | 0% |

The ratio across all requests is:

```text
(2 + 0) / (10 + 990) = 0.002 = 0.2%.
```

The average of the two host rates is 10%. The sum of the two rates is 20%. Both differ from the rate over total requests.

If the goal is catching one host with a high error rate, keep host grouping and design conditions fitting per-host volume. If the goal is service-wide impact, aggregate counts before dividing. Do not pick whichever yields a larger number just to make alerts fire easily.

### 6.2. Keep the Exact Same Request Set in Numerator and Denominator

Common scope mismatches:

- Numerator is production only while denominator includes staging.
- Numerator covers one route while denominator covers all routes.
- Numerator groups by region, denominator omits the matching region.
- Numerator excludes health checks while denominator still counts them.
- Error metric carries a `version` tag while total metric lacks it.

Each flaw can dilute ratios, inflate ratios, or prevent groups from evaluating. Copying identical filters is step one, yet you must also verify tags actually exist and share meaning in both sources.

For metric monitors, groups missing a required tag may not be evaluated the way you see on a dashboard. When adding `group by`, verify both group counts and whether critical targets dropped out of scope. [Missing Tags in Monitors](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/#tags-contain-na-values)

### 6.3. Do Not Let Totals Mask Localized Incidents

A service-wide rate can stay low while one small region fails heavily. That does not make the global math wrong; it shows protecting individual regions differs from measuring overall impact.

You may need two views with distinct roles: one global ratio and ratios by key groups. Not every view must send the same notification urgency. Recipients and actions determine required alert granularity.

## 7. Choose the Right Request Source When Using APM

Datadog trace metrics include operation-level `hits`/`errors` metrics with corresponding count types. Select the exact same operation and scope when forming ratios; operation names vary by language or integration. [Trace Metrics](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/)

For example, counting database-query span errors divided by HTTP requests is not automatically the HTTP request error rate. One request might call the database multiple times, retry, or gracefully handle dependency errors.

Identify a metric pair that truly represents requests at the boundary you need to protect. If using built-in APM metrics, verify whether error tagging matches business goals. An HTTP success whose payload holds a business failure may need a different signal.

Do not take trace counts searched in Explorer as the request-metric denominator. Retained searchable traces and trace metrics serve different roles. When sampling occurs before metrics generation—such as OpenTelemetry SDK sampling—metric coverage also needs verification. [Coverage and Sampling of Trace Metrics](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/)

The same logic applies to log-generated metrics: the metric may count log lines rather than requests. `as_count()` preserves count aggregation order, yet does not turn log units into request units.

## 8. Zeros, Missing Data, and Invalid Denominators

Cases to distinguish:

| Observation | Interpretation per data contract |
|---|---|
| `E = 0, N > 0` | Requests occurred and zero errored in the observed set: ratio 0 |
| `E > 0, N > 0` | Can compute `E/N` if set, units, and window align |
| `E = 0, N = 0` | No requests; `0/0` must not be treated as a measured healthy rate |
| `E > N` | Check double-counting, scope, timestamps, or error definition |
| One branch missing data | Insufficient to conclude a valid ratio or healthy system |

For COUNT/RATE queried with `as_count()` or `as_rate()`, Datadog aligns empty buckets to 0; `default_zero()` documentation recommends avoiding adding it to error-rate monitors using `as_count()`. [Default zero and count/rate](https://docs.datadoghq.com/dashboards/functions/interpolation/#default-zero)

That does not prove every case of missing series or lost collection means "zero errors." A source silent due to no events and a broken collector must be distinguished via data contracts and collection health signals.

Do not add `default_zero()` out of habit to flatten all gaps to 0. Nor replace the denominator with 1 or a tiny constant just to dodge invalid division without checking meaning. Those substitutions create a new metric that is no longer real request `E/N`.

Monitor arithmetic docs note that sparse data or zero denominators can render results invalid and cause skipped evaluations. Inspect both branches instead of staring only at the final formula. [Monitor Arithmetic and Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitor-arithmetic-and-sparse-metrics/)
## 9. Window, Delay, and Data Coverage Still Need Proper Configuration

Having the right aggregation order does not guarantee enough data for evaluation. If error metrics arrive before total metrics, the tail of the window can skew temporarily. If one branch is permanently lost, waiting longer will not fix the data.

Datadog notes division over very short windows is sensitive to numerator and denominator not yet being simultaneously available; evaluation delay or a better-suited window may be needed after verifying sources. [Division and Short Evaluation Windows](https://docs.datadoghq.com/monitors/guide/monitor-arithmetic-and-sparse-metrics/#short-evaluation-windows)

Illustrative example evaluated at 14:30 with a 5-minute window and 1-minute delay: data inspected shifts back to roughly 14:24–14:29. Both numerator and denominator must match that same range. Do not divide 14:24–14:29 errors by 14:25–14:30 requests just because two separate charts are open.

Decide separately:

| Option or factor | Question |
|---|---|
| Window | Which window holds enough traffic and fits detection lead time? |
| Evaluation delay | Do sources arrive late or skew between the two branches? |
| Require full window | Will naturally sparse data cause evaluations to skip? |
| Missing data | Do missing points mean no requests, no errors, or lost telemetry? |
| Recovery | What outcome shows the rate is no longer violating policy? |

With sparse metrics, requiring a full window can skip evaluations. Check cadence, gaps, and latency of each branch before choosing, rather than toggling full window as a blanket noise fix. [Monitor Coverage and No Data](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/)

Do not confuse full window with "every point was below threshold" or "statistically enough requests occurred." Those are different requirements. A window with steady data points can still contain just a handful of requests if sources aggregated them.

## 10. Even an Accurate Ratio Still Needs Traffic and Impact Context

One error out of two requests is 50%. That is the true ratio for those two requests, not a math error. Still, response may differ from a thousand errors out of two thousand requests despite both being 50%.

If you do not want notifications triggered by ratios over too few requests, explicitly design a minimum-traffic condition. Datadog guides adding a minimum request threshold for error-rate alerts. [Minimum request threshold](https://docs.datadoghq.com/monitors/guide/add-a-minimum-request-threshold-for-error-rate-alerts/)

Verify that the condition applies to **total requests in the exact same window and group**. Do not treat metric point counts as request counts, and do not compare RPS directly against "100 requests in 5 minutes" without proper unit conversion.

A design can also use two monitors—an error-rate monitor and a sufficient-requests monitor—combined when both hold. That is a policy beyond `E/N` alone and requires testing group matching and constituent states. [Combining Rate and Hit Count](https://docs.datadoghq.com/monitors/guide/non_static_thresholds/)

A sufficient-traffic gate can suppress alerts when requests vanish completely. Therefore, define how total traffic loss or telemetry loss is detected if that requires action. An error-rate monitor does not answer every availability question alone.

For low-traffic yet critical flows, do not exclude them from alerts by default. They may need a different policy based on event type, criticality, or active checks. The goal is actionable notifications, not merely fewer notifications.

## 11. Verifying an Evaluation Using Raw Counts

Pick one specific evaluation and rebuild its exact components. Do not merely compare a dashboard ratio line against a monitor status.

### Step 1: Record the Exact Configuration Checked

```text
Evaluation timestamp and time zone:
Window with evaluation delay:
Error metric, type, and unit:
Total metric, type, and unit:
Filters on each branch:
Group by:
Modifiers and rollup:
Threshold, operator, 0–1 or 0–100 scale:
```

Pull the actual saved configuration rather than relying on the monitor's title. If a metric type or modifier was recently changed, note whether you are verifying before or after the change.

### Step 2: Inspect Numerator and Denominator Separately

Build two underlying queries in a Notebook or appropriate view:

```text
A = sum:learning.checkout.errors{env:prod,service:checkout-api} by {region}.as_count()
B = sum:learning.checkout.requests{env:prod,service:checkout-api} by {region}.as_count()
```

Lines with `A =` and `B =` name components for explanation; in the UI, use supported aliases and query mechanics.

Pick the exact region and window. Check total counts in the same representation, keeping valid buckets and avoiding re-summing values that already represent whole-window totals.

If numerator or denominator disappears, investigate that branch first. Plotting only `A/B` can bury a source gap inside a confusing blank result.

### Step 3: Sum First, Then Divide

Record:

```text
Sum of E in window:
Sum of N in same window:
E/N, if N > 0:
100 × E/N:
```

With Section 2's illustrative data, the value to reproduce is 5/1,040, about 0.00480769. If a chart shows 8.02%, check whether per-minute rates are being averaged. If it shows 40.1%, check whether rates are being summed.

Do not merely rename a widget "full-window rate" while leaving pointwise math intact. Pick a verification method that genuinely preserves total E and total N prior to dividing.

### Step 4: Compare Against Evaluated Data

Datadog separates source data from data evaluated per window and aggregation. The `as_count` path can make history-graph numbers differ from evaluated results, because branch aggregation happens before the formula. [History and Evaluation Graphs](https://docs.datadoghq.com/monitors/guide/history_and_evaluation_graphs/)

Match exact group, timeframe, and delay when comparing. Then compare the numeric output to the threshold. With fractional threshold `0.05`, `0.00480769` is under 5%; do not compare percentage `0.4808` directly against `0.05`.

Editor previews show how current settings evaluate data. When reconstructing past incidents, remember backfilled data or edited settings can make today's visible history differ from what was available at the original time. [Preview When Configuring Monitors](https://docs.datadoghq.com/monitors/configuration/#preview-graphs)

### Step 5: Check State Transitions and Notifications Separately

If the numeric value is right yet no notification fired, check warning/alert thresholds, recovery, prior state, missing data, mutes/downtimes, and recipients. Do not alter the `E/N` formula to work around a delivery failure.

If messages include the ratio value, state the scale clearly. For instance, `0.06` is 6%, not 0.06%. In real message templates, verify rendered values rather than blindly appending a `%` sign after a variable.

## 12. Lab Exercise: Proving Aggregation Order

Use a learning environment or simulated data; no production errors need to be generated. The goal is explaining the exact number the monitor uses to decide.

### 12.1. Prepare Two Metrics or a Count Table

If using real sources, verify metadata and counting contracts. If using tables, clearly note values represent request counts per bucket, not raw RATEs.

Prepare at least two datasets:

- One with roughly equal denominators across buckets.
- One with skewed denominators like Section 2.

Uniform traffic helps check query wiring, yet can mask erroneous rate-averaging. Skewed traffic exposes weighting differences clearly.

### 12.2. Compute Three Different Results

For each dataset, calculate:

```text
A. ΣE / ΣN.
B. avg(E_i / N_i), across valid buckets.
C. Σ(E_i / N_i).
```

Write down the question each quantity answers. Do not just mark one number "right" and others "wrong"; the point is whether they match the goal of a rate over total requests.

### 12.3. Build an `as_count` Query

Create a test metric monitor or describe the config if real data is unavailable. Use `sum` over time, appropriate modifiers on both branches, and identical scope/`group by`.

If multiplying by 100 in the formula, align both thresholds and notifications to 0–100. If not multiplying, keep the 0–1 fraction scale and check boundary values.

### 12.4. Test Meaningful Scenarios

| Scenario | What to verify |
|---|---|
| `E = 0, N = 100` | Ratio is 0 if data is accurate and complete |
| `E = 5, N = 100` | Exact 5%; distinguish `>` from `>=` |
| `E = 6, N = 100` | 6%, above illustrative 5% threshold |
| `E = 1, N = 2` | 50%; check low-traffic policy |
| `E = 0, N = 0` | Must not be treated as a measured healthy ratio |
| Bucket `E/N` fluctuates with traffic | Window ratio matches total E divided by total N |
| One region fails, others normal | Grouping and aggregation match the protection question |
| One branch arrives late or misses | Evaluation, missing-data, and alert behavior are explained |

If unable to reproduce live in a learning environment, compute predictions on paper and mark them unverified. Do not treat a successful test notification as validating all data scenarios.

### 12.5. Save a Brief Record

```text
Request and error definitions:
Subset relationship between E and N:
Metric type, unit, and source:
Saved query:
Scope/group by and rationale:
Window, delay, and missing data:
Ratio scale and threshold:
Total E, total N, and reconstructed result:
Evaluated Data result:
Policy for low or zero traffic:
Limitations and untested cases:
```

## 13. Signs That Usually Call for Reviewing the Math

| Sign | What to inspect |
|---|---|
| Ratio changes wildly when zooming or changing rollup | Are bucket ratios being averaged/summed instead of keeping counts? |
| Ratio exceeds 100% when errors should be a subset | Do numerator/denominator duplicate, mismatch scope, skew timestamps, or differ in unit? |
| Adding hosts inflates ratio despite similar behavior | Are per-host ratios being summed? |
| Monitor and dashboard show different numbers | Do window, grouping, units, and evaluation path match? |
| Using `as_count` with time `average` | Check supported config and evaluation path's `sum` requirement |
| All empty periods show 0% | Is a zero-fill masking silent sources or invalid denominators? |
| Ratio is right yet alerts lack actionability | Review traffic, impact, scope, and notification policy |
| No alert when requests disappear | Error rate does not guard traffic loss or telemetry loss |

For an error-rate goal over total requests, keep the reasoning chain clear: count the exact same population, aggregate error counts and total requests within the same window, and only then divide. `as_count()` enables the right evaluation order in Datadog; overall alert quality still depends on sources, units, scope, missing data, and responder actions.
