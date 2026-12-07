# Metric-Based SLOs and the Good Events over Total Events Ratio

A service handling one million requests should not be evaluated with the same counting method as a service receiving only ten requests if the question is "what percentage of requests had a good outcome?" Metric-based SLOs help set objectives based on the count of good events within a chosen set of eligible events.

This lesson belongs to the **SLOs and Error Budgets** chapter, focusing on defining good/total, building counting queries in Datadog, and verifying the meaning of the ratio. The metrics, services, figures, and targets below are hypothetical for lab purposes. This article does not itself send telemetry, execute queries/APIs, create SLOs, or modify account configurations.

## 1. Metric-Based SLOs Measure an Event Ratio

With a metric-based SLO, the SLI is calculated as total good events divided by total events within the evaluation window. This is a volume-weighted, event-count calculation, distinct from calculating the percentage of healthy time. See [SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

Self-constructed objective example:

```text
Over the past 30 days, at least 99.9% of valid checkout requests
in the lab environment have a good outcome under the agreed contract.
```

This statement has four components:

| Component | Question to Answer |
|---|---|
| Event | Is one request, transaction, or job the unit? |
| Eligible | Which events fall within the measurement scope? |
| Good | What condition makes an event meet the requirement? |
| Target/window | What is the required ratio and evaluation period? |

The SLI is the measured result; the SLO is the target placed on that result over a time period. An SLO is not by itself a customer SLA and does not automatically create contractual terms; here we are only designing operational objectives for a lab.

A good event may be a request returning the right result, a job completing, or a request completing fast enough. Do not choose an indicator simply because a chart already exists; start from the experience or outcome to protect.

## 2. Define the Eligible Event Set First

Total events do not necessarily mean every log line, every span, or every function call. They are the set of events belonging to the defined objective.

A lab contract might state:

```text
Unit: one checkout request execution at the chosen service boundary.
Scope: service checkout, environment lab, designated business route.
Source: one metric emission point capable of recording the request outcome.
Out of scope: health checks and non-target test traffic, per lab convention.
Retry: specify whether counting each attempt or one transaction across retries.
Timeout/cancel: specify whether classified as bad, out of eligible scope, or another category.
```

These lines are choices for the example, not default rules for all systems. For a user-transaction objective, counting retries as independent requests can differ substantially from counting one final transaction.

Choosing the measurement boundary also matters. Clients, load balancers, and the application may observe different sets of requests. If a request fails before reaching the application, a counter emitted only when the handler completes will miss part of the client experience.

Do not exclude an event merely because it is bad. If timeouts belong to the experience being protected, there must be a way to record them in the eligible set and classify them per contract. Dropping all failures that lack an HTTP response from the denominator can make the SLI look good while users experience real errors.

HTTP status codes also need interpretation relative to the objective. A `4xx` may be the proper response to invalid input, or it may reflect a broken authentication flow. A `2xx` does not always prove a business transaction succeeded if the application encodes errors differently. Do not apply a generic status mapping without reading the service's semantics.

## 3. Good Must Be a Subset of Total

Notation in window W:

```text
T = number of eligible events in total.
G = number of eligible events classified as good.
B = number of eligible events classified as bad.

If good and bad partition the entire eligible set without overlap:
T = G + B
SLI = G / T = G / (G + B), when T > 0.
SLI (%) = 100 × G / T.
```

Conditions to maintain:

| Condition | Meaning |
|---|---|
| `G ≥ 0`, `B ≥ 0`, `T ≥ 0` | Counts align with contract |
| `G ≤ T` | Good belongs to the same population as total |
| Good and bad do not overlap | One event is not both good and bad under the same measure |
| Do not drop unclassified eligible events | Know how pending/unknown-outcome events are handled |
| Same unit and measurement boundary | Do not divide requests by spans or attempts by transactions |

If the source only counts completed events, specify how pending cases and cases that never produce an outcome are handled. An unclassified event does not automatically turn into good, bad, or an event allowed to be dropped from the objective.

If using the formula `G = T - B`, ensure B is a subset of T. Two metrics from two sources with different scopes, timestamps, or sampling can make subtraction meaningless, even if the chart looks plausible.

When seeing `G > T`, do not simply clamp the result at 100% and ignore the issue. Find the cause—such as scope mismatch, duplicates, different counting sources, metric type, or time alignment. Clamping a ratio into a valid range does not make the measurement valid.

## 4. Sum Counts First, Divide Later

Across non-overlapping buckets or groups sharing the same contract:

```text
Window-wide SLI = Σ Gᵢ / Σ Tᵢ
```

Do not take an unweighted average of individual ratios when measuring the percentage of good events. Self-constructed example:

| Data Slice | Good | Total | Individual Ratio |
|---|---:|---:|---:|
| A | 9 | 10 | 90% |
| B | 990 | 990 | 100% |
| Overall | 999 | 1,000 | 99.9% |

The average of 90% and 100% is 95%, different from 999/1,000 = 99.9%. For a per-request objective, slice B has more events and therefore carries greater weight.

Likewise, do not sum percentages and divide by the number of hosts, endpoints, or minutes as a substitute for event counting. If the true goal is "whether each minute is good or bad," that is a time-based SLI model requiring its own definition.

Volume-based calculation has a consequence to understand: a low-traffic group can be performing very poorly while the overall result still passes. That does not make the calculation wrong; it shows that the overall SLO protects a different population from a dedicated objective for that group. If the small group is a critical journey, review appropriate objectives and reporting rather than expecting one global ratio to guarantee every group meets target.

Do not arbitrarily sum overlapping groups. If the same request is counted at both the gateway and the application, adding both sources as "total" can count one experience multiple times.

## 5. Good/Total in Formula vs. Good/Bad in the UI

Datadog documentation currently guides creating **By Count** SLOs using two queries—good events and bad events—with `total = good + bad`. Direct total-events definitions are marked legacy; creating a total-query style configuration is done via API, while existing legacy configurations can still be edited via UI/API. See [Metric-based SLOs — Define queries](https://docs.datadoghq.com/service_level_objectives/metric/#define-queries).

The two expressions are mathematically equivalent when the contract is sound:

| Declaration Style | Logical Denominator |
|---|---|
| Good and bad | `G + B` |
| Good and total | `T` |

The lesson title uses the good/total ratio to describe the meaning of the SLI. That does not mean every creation UI still has a field named "Total events" as in older guides.

The API currently provides `sli_specification.count` for good combined with bad or total formulas; supply only one of the bad or total formulas per schema. The legacy `query.numerator/denominator` fields remain supported for compatibility. Refer to [Create an SLO object](https://docs.datadoghq.com/api/latest/service-level-objectives/create-an-slo-object/).

When reading an existing configuration, identify which representation it uses before editing. Do not put total count into the bad events field: doing so turns the denominator into `good + total`, double-counting the good portion.

## 6. Choosing the Right Counting Metric

Datadog requires sources for metric-based SLOs to be COUNT, RATE, or percentile-enabled DISTRIBUTION metrics per the corresponding guidance. Do not use an existing percentage gauge as if it were an event count; see [Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/).

COUNT and RATE describe change differently: COUNT is an absolute amount per interval; RATE is normalized per second. The `.as_count()` modifier expresses counts within supported metric-type semantics; it does not turn any arbitrary gauge into an accurate event counter. See [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/).

Lab source design examples:

| Source | What to Verify |
|---|---|
| Completed-request counter | How many times is each eligible event recorded, and when is the outcome classified? |
| Integration request rate | Are the normalization interval, timestamps, and conversion to count in the query accurate? |
| Duration distribution | What event does each observation represent, in what unit, and are failed events recorded? |
| Log/span-derived metric | What are the source dataset, filters, sampling/ingestion, and metric creation point? |

A raw cumulative counter sent as a gauge can contain the total since process startup. Summing those absolute values over time does not equal the request count in the window. Handle the metric type and semantics properly at the source/query, including reset behavior, rather than adding `.as_count()` out of habit.

Similarly, counting the number of metric datapoints received is not counting requests. One datapoint may represent 500 requests in a flush interval; "count of datapoints" and "sum of event counts" are two different measurements.

## 7. Example Good and Bad Queries from the Same Metric

Suppose the lab already has a COUNT metric named `lab.checkout.requests`. The contract specifies that each eligible event is recorded exactly once, outcome takes only `good` or `bad`, and legitimately excluded traffic is not emitted to this metric. Both outcomes share the same timestamp and tag semantics.

Good query:

```text
sum:lab.checkout.requests{env:lab,service:checkout,outcome:good}.as_count()
```

Bad query:

```text
sum:lab.checkout.requests{env:lab,service:checkout,outcome:bad}.as_count()
```

The logical denominator is the sum of good and bad. If the metric obeys the contract and contains only these two outcomes for this population, a total query for cross-checking could be:

```text
sum:lab.checkout.requests{env:lab,service:checkout}.as_count()
```

These queries illustrate hypothetical metrics, have not been executed, and do not confirm data exists. Verify types, tags, and actual data before using them.

At the source, if an event is emitted as good and then also emitted as bad upon retry or final outcome, total can increment twice. Decide whether an event is an attempt or a transaction and emit counts according to that decision.

If using two separate metrics `requests.total` and `requests.errors`, good can be computed as total minus errors when errors are a subset in the same scope. Do not rely solely on metric names: errors here must share the same counting unit, not inner exception counts within a request that could exceed the request count.

Modifiers and aggregators cannot compensate for a broken contract. Both numerator and denominator must share the same event definition, reset/flush handling, and dimensions needed for the measurement.

## 8. Illustrative API Structure Using Good/Bad

The JSON snippet below illustrates the current `sli_specification.count` over two lab queries. This is configuration content for reading and learning, not a request that has been sent. Permissions to create SLOs and API/site settings must match the assigned environment.

```json
{
  "type": "metric",
  "name": "[LAB] Checkout good events",
  "description": "Good / (good + bad) per checkout lab contract.",
  "sli_specification": {
    "count": {
      "good_events_formula": {
        "formula": "query1"
      },
      "bad_events_formula": {
        "formula": "query2"
      },
      "queries": [
        {
          "data_source": "metrics",
          "name": "query1",
          "query": "sum:lab.checkout.requests{env:lab,service:checkout,outcome:good}.as_count()"
        },
        {
          "data_source": "metrics",
          "name": "query2",
          "query": "sum:lab.checkout.requests{env:lab,service:checkout,outcome:bad}.as_count()"
        }
      ]
    }
  },
  "thresholds": [
    {
      "target": 99.9,
      "timeframe": "30d"
    }
  ],
  "tags": [
    "env:lab",
    "service:checkout",
    "team:checkout-lab"
  ]
}
```

Check the official schema at [Create an SLO object](https://docs.datadoghq.com/api/latest/service-level-objectives/create-an-slo-object/). The 99.9% target and 30-day window are only choices in the example, not inferred automatically from the metric.

If you need to express good/total via API, the schema also provides `total_events_formula` as an alternative to `bad_events_formula`. Logical example when `query1` is good and `query_total` is total: the good formula uses `query1`, the total formula uses `query_total`; do not add total as a bad source.

When reading an older SLO using `query.numerator` and `query.denominator`, treat numerator as good and denominator as eligible total. Only convert representation styles after verifying scope and count equivalence; renaming fields does not guarantee both configurations measure the same population.

Do not place API keys/tokens in lessons or shared JSON configs. Deployment identity, secret storage, and canonical config sources belong to the environment's operational responsibilities.

## 9. Keep Scope and Groups Consistent

A common mistake is having the numerator measure service A in lab while the denominator includes production or multiple services. The ratio still sits between 0 and 100, yet no longer answers the original question.

Check layer by layer:

| Component | What Must Match |
|---|---|
| Service/environment | Good and bad/total cover the exact same set to protect |
| Region/route/tenant if any | Same inclusion and exclusion rules |
| Group keys | Parts being compared or summed have the same semantics, without overlap |
| Window/timestamp | Calculated over the same interval and same event-to-bucket assignment |
| Metric type/unit | Compatible event counts, not mixing requests with datapoints or seconds |
| Correction/exclusion | Know which intervals or events are excluded from calculation |

Metadata `env:lab` on the SLO object helps organize resources; it does not automatically change query filters. Naming an SLO "checkout production" likewise does not stop the query from counting lab.

When viewing by group, configure grouping accordingly and verify groups have data across components. Missing group tags on one source can create gaps or mismatched comparisons; adding tags onto the SLO object does not fix source data.

Dashboards can also scope SLO widget results using filters for display without editing the underlying SLO definition. See [Scope metric-based SLO queries](https://docs.datadoghq.com/dashboards/guide/slo_graph_query/). Therefore, before concluding an SLO calculates wrongly when two screens show different ratios, check display filters, groups, and timeframes.

An overall SLO and a group row answer two questions with different scopes. State clearly which result is being used when communicating service health or reading the error budget.

## 10. Verifying Metric Source Coverage

A metric-based SLO measures the events the system counts. To treat it as representative of the experience being protected, you must understand which events are not recorded or are sampled.

For custom counters, inspect where the metric is emitted and all error paths: are early rejections, timeouts, process crashes, or retries represented per contract? You cannot use a counter emitted only on success as sole evidence that no failures occurred.

For APM, distinguish standard trace metrics from custom metrics generated from a selected set of spans. [Trace Metrics](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/) explains sources and interactions with sampling; verify the actual instrumentation/collection pipeline in use rather than inferring coverage from seeing traces in Explorer.

For log-derived metrics, understand the ingested set and metric-generation filter; it is not automatically equivalent to logs visible in an index. See [Generate Metrics from Ingested Logs](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/). Also verify whether logs can be dropped before the metric-generation point or emitted redundantly by pipeline design.

Self-constructed bias example:

```text
Hypothetical complete observation source:
Good = 9,900; Bad = 100; Total = 10,000 → SLI = 99%.

If the ingestion path drops 90 bad events while keeping all good events:
Observed good = 9,900; Observed bad = 10;
Observed SLI = 9,900 / 9,910 ≈ 99.8991%.
```

The observed result is higher even though true quality did not change. Thus, "both queries have data" is not enough to prove coverage.

If both good and bad are sampled, the ratio can remain useful for certain objectives, yet still carries uncertainty and conditions around how sampling works. Do not assume arbitrary sampling preserves ratios, or apply a generic multiplier to fix biased sampling without understanding the source.

Keep an appropriate verification source, such as counters at another boundary or authorized transaction statistics. The goal is spotting measurement gaps, not collecting all data indiscriminately.

## 11. Latency SLOs Must Count Events Meeting the Threshold

For the goal "99% of requests faster than 300 ms", you need the count of requests meeting the condition, not a p99 value as the numerator. A percentile has time units; good/total need matching event-count units.

Datadog supports threshold queries on percentile-enabled distributions: use **count values...** with a threshold and operator to count observations meeting the condition. See [Distributions — Threshold Queries](https://docs.datadoghq.com/metrics/distributions/#threshold-queries).

A dedicated latency design might look like:

```text
Population: all valid request duration observations per contract.
Metric unit: seconds.
Good: duration < 0.300.
Bad: duration >= 0.300.
Total: good + bad in the same population.
```

If the metric uses seconds and you enter 300 thinking milliseconds, the measurement becomes a different objective. Also lock in `<` vs. `<=` so events right on the boundary are clearly classified.

A latency SLO over requests with observed durations is not automatically a "successful and fast requests" SLO. Self-constructed example:

| Event | Outcome | Observed Duration | Good if goal is successful and < 300 ms? |
|---|---|---:|---|
| 1 | Success | 100 ms | Yes |
| 2 | Success | 400 ms | No |
| 3 | Error | 50 ms | No |
| 4 | Timeout | No observation in current source | Must be handled per contract, not silently dropped |

Simply counting durations below a threshold can treat fast failures as good and miss timeouts lacking observations. For a combined objective, classify at the source or query with correlated dimensions satisfying both conditions for the same event.

Do not multiply the success ratio by the fast ratio to infer the successful-and-fast ratio without information on the intersection of the two sets. Bad events in each may or may not overlap; marginal ratios do not uniquely determine how many events satisfy both simultaneously.

## 12. Distinguishing Zero Traffic from Missing Data

Mathematically, if `T = 0`, the ratio `G/T` is undefined. Do not assign 100% simply because no errors were observed, nor 0% as if requests had failed.

| Situation | Interpretation to Maintain |
|---|---|
| `T > 0`, `G = 0`, valid source | Counted events contain no good events |
| `T > 0`, `G = T`, valid source | All counted events in the set are good |
| `T = 0`, confirmed zero traffic | No events yet to compute a ratio for that slice |
| Query has no points, unverified source | May be collection loss or wrong scope; do not conclude zero traffic yet |
| Only good or bad has data under event-driven contract | Must verify what no emitted points on the other side means |

Read the SLO's actual status/calculation error in the relevant UI/API and keep counts for explanation. The table above describes measurement semantics, not a claim that every SLO type or UI displays the exact same status for every empty case.

If a source only emits bad on error, missing bad points may follow the contract. If a source is supposed to emit steadily but stops, the same missing-point pattern is a coverage issue. You need evidence of ingestion-pipeline health, not merely a fill function to make a number appear.

A 30-day window holding older data can still produce a ratio even after recent data stops arriving. Therefore, monitor freshness/coverage separately when needed. Do not use the fact that an SLI still has a value as sole proof that the source is active.

## 13. Target and Window Must Accompany Event Semantics

Datadog supports rolling SLO windows such as 7, 30, and 90 days by configuration. A target without a timeframe is missing part of its definition; see [Service Level Objectives — Configuration](https://docs.datadoghq.com/service_level_objectives/#configuration).

With the example `99.9% good events over 30 days`, what matters is the event count in that window. It does not mean allowing a fixed number of downtime minutes regardless of traffic.

Self-constructed example: one million eligible events with a 99.9% target corresponds to at most 1,000 bad events to still meet the target under this count. Converting 0.1% of 30 days into minutes is a different time-based calculation; do not substitute it directly for an event budget.

Rolling windows also shift continuously. As older events leave the window and new events enter, the SLI can change even without configuration changes. A past error burst aging out can improve the ratio; that does not prove the request path was just fixed at the moment the ratio changed.

When viewing multiple targets/windows, read the exact pair displayed. Do not compare a 7-day ratio against a 30-day target without stating the comparison explicitly. Likewise, a chart narrowed by a dashboard filter does not alter the underlying SLO definition.

In the description, note the relevant timezone or time boundaries when reconciling data, especially if the team also maintains separate calendar-period reports. Manual report periods and the current rolling window may not align.

## 14. Connecting Good/Total to Error Budget

Let the target as a fraction be `p`, with `0 < p < 1`. For an observed event set with `T > 0`:

```text
Bad events: B = T - G.
Bad budget for this set: E = (1 - p) × T.
Remaining budget in events: E - B.
Remaining budget percentage: (E - B) / E × 100%.
```

Self-constructed example:

| Quantity | Value |
|---|---:|
| Total T | 1,000,000 |
| Good G | 999,200 |
| Bad B | 800 |
| SLI | 99.92% |
| Target | 99.9% |
| Bad budget E | 1,000 |
| Remainder | 200 events, or 20% of budget |

Here the SLI is 99.92%, and remaining budget is 20%. The two numbers do not share the same denominator: SLI divides by total events; remaining budget divides by allowed errors under the target.

Using percentages, Datadog states the formula:

```text
Error budget remaining (%) =
100 × (SLI% - target%) / (100 - target%).
```

Refer to [Service Level Objectives — Error budget calculation](https://docs.datadoghq.com/service_level_objectives/#configuration).

Budget remaining can go negative when allowed errors are exceeded. A 100% target makes the budget 0 and causes division-by-zero issues for budget calculations/alerts; therefore a target under 100% is required to use budget features properly per product docs.

"200 events remaining" in the example is relative to T and the currently observed window. It is not a fixed reserve for the future: new requests change T, while the rolling window drops old events. Do not use it to promise the system is allowed to fail exactly 200 more times under all circumstances.

Error budgets help interpret reliability against the target. Operational decisions when budget drops require team processes and impact context; a lab target does not by itself set deployment policies or freeze feature development.

## 15. Configuration Workflow in Datadog

When the environment has suitable metrics and the exercise allows creating an SLO, you can follow this flow:

1. Open the SLO area and choose to create a **By Count** SLO in the current UI.
2. Select good and bad queries from the same contract, using appropriate metric types/aggregations.
3. Cross-check displayed filters, groups, and counts against expectations.
4. Pick the target and timeframe, e.g., 99.9% over 30 days in the lab.
5. Write the name, population description, good/bad conditions, unit, owner, and relevant investigation links.
6. Review the configuration before saving; after saving, inspect the definition and actual numbers.

Verify current UI steps at [Metric-based SLOs — Setup](https://docs.datadoghq.com/service_level_objectives/metric/#setup). If editing a legacy SLO using a total-events query, recognize that representation rather than filling fields from memory of a different UI.

Metadata can include `service:checkout`, `env:lab`, `team:checkout-lab` per the organization's actual conventions. Metadata aids search/management; data filters still reside inside the queries as distinguished earlier.

In the description, prioritize details that help an on-call or maintainer understand semantics:

```text
At which boundary a request is counted.
Which events belong to the population and exclusion rules.
How good/bad are classified, including timeouts and retries.
Metric type, unit, and queries/filters/groups.
Target, timeframe, and count-verification source.
Owner and known coverage limitations.
```

An SLO is a measurement objective resource, not an automatic page whenever a bad request occurs. If error budget or burn-rate alerting is needed, design suitable monitors/notifications as a separate step based on response goals; this lesson focuses on the good/total measurement.

When a metric source changes semantics, do not simply keep the same SLO name and treat before/after history as equivalent. Record the contract version, effective timestamp, and how to interpret data inside a window spanning both eras.

## 16. Verifying Both Counts and Semantics

Good verification starts with a small set with known outcomes and a clear contract. Do not match only the final percentage, because two errors can temporarily cancel each other out.

| Test Case | Math/Semantics Expectation |
|---|---|
| 100 good, 0 bad | T = 100; SLI = 100% over counted set |
| 0 good, 100 bad | T = 100; SLI = 0% |
| 99 good, 1 bad | T = 100; SLI = 99% |
| 0 good, 0 bad, confirmed zero traffic | T = 0; do not assign a good ratio |
| One event emitted twice | Must detect contract violation if meant to count once |
| Unclassified outcome | Address per contract, do not silently ignore |
| One query changes environment | Must catch that scopes are no longer equivalent |
| Good greater than total | Investigate data/configuration before trusting the ratio |

With real authorized data, pick known intervals including normal, faulty, low traffic, and missing telemetry cases. Compare counts over the same time against a verification source, keeping unverified segments separate.

A chart that looks right does not prove timed-out requests entered the denominator. If tests only cover successful responses, note that error paths remain unverified.

Corrections must also be surfaced when comparing numbers. Datadog status corrections can exclude good and bad events during a correction window from metric-based SLO calculations; see [SLO status corrections](https://docs.datadoghq.com/service_level_objectives/#slo-status-corrections). When two results differ, check corrections, scope, and time. Do not use corrections to hide collection failures or arbitrarily drop incidents from objectives.

If using custom metrics or adding groups/tags, document actual investigation needs before expanding granularity. Monitor configuration and usage of the collection source; do not assume adding many dimensions is necessary just because an SLO can display many rows.

## 17. Practices That Easily Distort SLO Meaning

| Practice | Issue to Fix |
|---|---|
| Averaging per-minute percentages | Each minute can have different event counts; need ratio of summed counts |
| Using a `success_percent` gauge as good count | Percentage does not share units with total requests |
| Using p99 duration as numerator | Duration is not a good-event count |
| Entering total count into the bad box | Denominator becomes good + total instead of total |
| Filtering good by one scope, total by a wider scope | Good does not represent the evaluated population |
| Excluding timeouts for lacking response codes | Can drop bad in-scope experiences from the denominator |
| Summing all spans as total requests | One request can emit many spans, mismatched event boundary |
| Changing SLO metadata to switch environment | Metadata does not change query data filters |
| Treating no error points as zero errors | Must verify emission contract and ingestion path |
| Relying only on overall SLI to assure all groups are good | Volume-weighted calculation can hide low-traffic groups |
| Changing queries and reading the window as unchanged contract | Must record timestamp, semantics, and comparability |
| Clamping any result to 0–100% to ignore anomalies | Can hide scope mismatches, duplicates, or bad counts |

There is no magic query that fixes everything without defining events and sources. When numbers look strange, go back to G, B, T, and the contract invariants before tuning the target.

## 18. Practice Exercise: Manual Calculation and Configuration Check

The exercise below uses completely self-constructed figures. Pick a window W; assume slices A/B/C are non-overlapping and follow the same event contract:

| Slice | Good | Bad | Total | Notes |
|---|---:|---:|---:|---|
| A | 990 | 10 | 1,000 | Valid data present |
| B | 90 | 10 | 100 | Valid data present |
| C | 0 | 0 | 0 | Confirmed zero traffic |

Results to calculate:

```text
G = 990 + 90 = 1,080.
B = 10 + 10 = 20.
T = 1,000 + 100 = 1,100.
SLI = 1,080 / 1,100 × 100% ≈ 98.1818%.
```

Slice A's ratio is 99%, B's is 90%; the unweighted average is 94.5%, different from the event-based SLI. Slice C adds no events to the total and should not be assigned a fake percentage to enter an average.

To practice reading error budgets, pick a hypothetical 98% target solely for this calculation:

```text
Bad budget E = (1 - 0.98) × 1,100 = 22 events.
Observed bad = 20.
2 events remaining on this observed set.
Budget remaining = 2 / 22 × 100% ≈ 9.09%.
```

The 98% target here serves arithmetic practice, not a reliability recommendation for production checkout. It differs from the 99.9% target in the earlier configuration example; when comparing results, use the matching target and window pair.

Next, add slice D where the query is empty without knowing whether there was zero traffic or lost data. Do not fill D's good/bad with 0 and conclude the entire population's SLI is verified. You can report 98.1818% for the observed A/B dataset while noting D's coverage is unconfirmed.

Finally, write a contract and two illustrative queries for the lab source, cross-checked against the good/bad JSON shown. If you have an account and permission to practice, read the counts in the configuration and compare against an appropriate verification source; otherwise, stop at a design specification with clear expected outcomes.

Exercise outputs include formulas, counts, target/window, handling of C/D, and conclusion limitations. A standalone percentage is not enough for others to evaluate whether the SLO reflects the experience to protect.

## 19. Documentation Template for a Metric-Based SLO

You can use the following template for measurement handoff:

```text
SLO name / site / owner:
Experience or objective to protect:
Event unit and measurement boundary:
Eligible population and agreed exclusions:
Retry / timeout / cancel / unclassified outcomes:
Good and bad conditions; T = G + B rule:
Metric name/type, unit, and emission point:
Query/filter/group for each component:
Representation style: good/bad or good/total:
Coverage, sampling, duplicates, and freshness to monitor:
Target and timeframe:
Dataset on which counts/SLI/budget were reconciled:
Corrections or contract changes in window:
Verification source and error paths tested/untested:
Related metrics, logs, traces investigation resources:
Deployment identity/config source of truth and remaining limits:
```

A metric-based SLO is meaningful when good and total refer to a clearly defined set of events. Keeping the contract intact, summing counts before dividing, and checking coverage make the ratios Datadog displays a useful basis for discussing reliability and error budgets.
