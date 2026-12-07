# Combining Metrics to Determine Incident Timing and Impact Scale

A rising CPU line or a monitor flipping to ALERT does not yet tell you when the incident started or how many tasks were affected. Answering those two questions requires combining metrics with the same scope, understanding counting units, and keeping data limitations explicit.

In Datadog, you can place traffic, errors, latency, business outcomes, and resources side by side to reconstruct progression. Metrics help pinpoint where deeper investigation is needed; logs and traces can add detail afterward.

This lesson uses a hypothetical scenario: order creation in `checkout-api` experiences elevated errors and latency in one region. All metric names, numbers, thresholds, and timestamps are constructed by the lesson to illustrate methodology, not default Datadog data.

## 1. Lock Down the Two Questions to Answer

Timing question:

> Within what interval did the symptom start and end, given the precision of available data?

Scale question:

> Within that scope, how many requests or tasks failed the criteria, which cohort was affected, and what is the denominator?

A target statement:

```text
Service: checkout-api
Environment: prod
Operation: order creation
Initial scope: all regions, then sliced by cohort
Investigation window: 08:45–09:30 UTC
Criteria to inspect: technical errors or processing time exceeding chosen threshold
```

Without a definition of “failing,” scale cannot be calculated consistently. Timeouts, HTTP errors, slow requests, and incomplete orders are related phenomena that do not always overlap completely.

Never use a percentage lacking a denominator to describe impact. “5% errors” must state 5% of which requests, over what time, counted where, and whether retries are included.

## 2. Select Metrics by Role

| Group | Question | Conceptual example |
| --- | --- | --- |
| Traffic | How much activity is happening? | Requests, tasks started |
| Errors | Which activities failed to complete? | Timeouts, failed requests |
| Latency | How long did activities take? | Duration distribution, p95 |
| Business outcome | Did users receive the expected result? | Orders completed on time |
| Queues | Is work accumulating? | Backlog, item age |
| Resources | Are there signs of capacity limits? | CPU, memory, connection pool |
| Collection | Is data fresh and complete? | Latest point, reporting sources still active |

Start from symptoms close to user outcomes, then add resources to look for explanatory leads.

Example:

```text
Order-creation errors increased.
Latency also increased.
Request volume stayed near baseline.
Backlog grew.
Connection pool grew busier.
```

This chain of observations is more useful than simply saying “the database has a problem.” It still does not prove causal order; keep each statement at the level of evidence currently held.

## 3. Establish a Semantic Contract for Each Metric

Before combining, document what each metric measures:

| Property | Question |
| --- | --- |
| Entity | Request at gateway, service, or dependency? |
| Recording point | Start, end, or snapshot? |
| Unit | Requests, bytes, seconds, percent, or tasks? |
| Data type | Count, rate, gauge, or distribution? |
| Scope | Which service, env, endpoint, region? |
| Retries | Does it count every attempt? |
| Coverage | Any sampling or uninstrumented paths? |
| Aggregation | Summed over what, averaged over what? |

Datadog metric types affect querying and display. COUNT describes occurrences within an interval; RATE normalizes per second; GAUGE is a snapshot value per its submission semantics. Types can be checked in the Metrics Catalog. [Metrics Types](https://docs.datadoghq.com/metrics/types/).

Queue depth is a gauge. Summing queue depth snapshots over time does not produce “number of delayed tasks.” A request rate is requests/second. Summing displayed values without accounting for the time interval does not produce an accurate total request count.

Keep metric submission type distinct from how the application expresses it. Do not change a metric's type just to make a calculation look right; verify its definition and submission pipeline first.

## 4. Keep Identity and Scope Consistent When Comparing

Metrics can only be combined when their scopes are compatible.

```text
service = checkout-api
env = prod
operation = place_order
region = per actual data
```

This is an illustrative convention. In real systems, tag and endpoint names may vary.

Pairs commonly mismatched:

| First metric | Second metric | Problem |
| --- | --- | --- |
| Errors of order-creation endpoint only | Requests of entire service | Denominator dilutes rate |
| Region-a | All regions | Different scopes |
| HTTP attempts at gateway | Unique orders | Different counting units |
| Tasks started | Tasks completed in the same minute | Processing delay exists |
| Host-wide CPU | One constrained container | Different resources |
| Duration in seconds | Threshold interpreted as milliseconds | Wrong unit |

If tags are missing on one metric, do not invent assumptions to join them. Record that the dimension cannot be computed there, or use another source with clearer semantics.

Also do not sum requests at the gateway, service, and dependency into total user requests. The same request can appear at multiple layers.

## 5. Choose a Fixed Window and Clear Timezone

In Datadog, there are sliding, growing, and fixed windows. Queries run in UTC, while time frame selection relates to the browser timezone and selected display settings. [Custom Time Frames](https://docs.datadoghq.com/dashboards/guide/custom_time_frames/).

For an investigation record, prefer documenting a fixed window:

```text
2026-11-29 08:45:00–09:30:00 UTC
```

The window should include:

- A baseline segment before symptoms.
- The symptom phase.
- A segment after action or after signals change.
- Enough data to recognize normal patterns.

Do not write “last 30 minutes” in historical notes without recording the observation timestamp. Someone opening it later may see a different dataset.

When comparing multiple graphs, check each widget's actual time window. Being on the same dashboard is not enough to prove every widget uses the same range or filters.

## 6. Understand Resolution and Rollup

Datadog uses time aggregation for metric queries. `.rollup()` lets you select the aggregation method and interval subject to query constraints; the desired interval cannot be smaller than the rollup applied by the query. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/).

Consequences when pinpointing timing:

| View | What can be seen | Limitation |
| --- | --- | --- |
| Long window, large buckets | Overall period trend | A short spike may be smoothed out |
| Narrow window, small buckets suited to data | Clearer onset point | Does not create uncollected data |
| Moving average | Reduces noise | Can blur boundaries |
| Bucket max | Peak height | Does not mean every request hit that level |
| Bucket avg | Average | Can hide a severely degraded small subset |

Do not zoom down to seconds and assert second-exact timing if the source only reports per-minute data.

Example phrasing:

> Bucket 09:05–09:06 is the first bucket with an error rate above baseline in the viewed data. Request-level onset timestamp has not been determined.

This is better than claiming “the incident started at exactly 09:05:00” from an aggregated point.

## 7. Separate Symptom Time from Alert Time

Monitors have their own query, evaluation window, and logic. On the status page, Evaluated Data shows evaluation results; Source Data shows underlying query data; Transitions shows state changes per group when supported by the UI/monitor. [Status Graphs](https://docs.datadoghq.com/monitors/status/graphs/).

Example:

```text
09:05–09:06: first error bucket rises.
09:06–09:08: errors stay elevated.
09:09: monitor transitions to ALERT.
09:10: on-call starts investigating.
```

These four timestamps do not mean the same thing:

| Timestamp | Meaning |
| --- | --- |
| Symptom in data | What the system exhibited |
| Monitor state transition | Evaluation condition satisfied |
| Notification | When the paging mechanism fired |
| Responder pickup | When the team became aware and acted |

When calculating the impact window, do not automatically take the alert timestamp as the start time. When evaluating detection speed, keep these timestamps to see where delay lies.

Similarly, monitor recovery can occur after fresh data has improved because the evaluation window still contains the bad period. Or state may be affected by missing data; inspect the source data directly.

## 8. Build a Minimal Investigation Graph Set

In Datadog's graph editor, define metric, filter, time aggregation, space aggregation, and functions; give titles that describe content. Metrics Explorer or Notebooks can also be used for exploration. [Querying](https://docs.datadoghq.com/dashboards/querying/).

Suggested graph set:

| Label | Content | Question |
| --- | --- | --- |
| G1 | Total requests and requests/second | Did traffic rise, drop, or disappear? |
| G2 | Failed requests and error rate | Absolute and relative error levels? |
| G3 | Duration distribution or p50/p95/p99 | How large is the slow group? |
| G4 | Business outcome and backlog | Are end tasks being blocked? |
| G5 | Relevant resources/dependencies | Which explanatory path to check? |

You do not need to stack all five onto a single axis. Requests/second, percentages, and milliseconds have different units. Side-by-side graphs with clear axes and legends are usually easier to read.

Keep the same time range and meaningful filters. If G5 is a separate dependency, state the relationship clearly instead of naming it identically to the primary service graphs.

## 9. Query Example with Hypothetical Metrics

Suppose the system emits two count metrics with the same scope and unit:

```text
example.checkout.requests
example.checkout.errors
```

The errors metric counts the subset of failed requests per an agreed definition; requests counts all requests at the same measurement point. These names do not exist by default in Datadog.

Illustrative query form:

```text
a = sum:example.checkout.requests{service:checkout-api,env:prod,operation:place_order} by {region}.as_count()

b = sum:example.checkout.errors{service:checkout-api,env:prod,operation:place_order} by {region}.as_count()

formula = 100 * b / a
```

Enter each query and formula in the editor according to real data; do not paste the entire block as a single query. Numerator and denominator must share compatible scope, grouping, and buckets.

For monitors, `.as_count()` also has a dedicated evaluation path affecting the order of summation and division. Datadog documentation distinguishes the ratio of sums from aggregating after dividing each point. [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

Do not treat a syntax-error-free query as confirmation that the numbers are correct. Cross-check a small window against source data or an independent calculation with the same definition.

If the denominator is zero or data is missing, do not interpret it as 0% errors.

## 10. Compute Rates from Total Numerator and Appropriate Denominator

Two cohorts in a hypothetical window:

| Region | Requests | Failed requests | Error rate |
| --- | ---: | ---: | ---: |
| region-a | 10,000 | 2,000 | 20.0% |
| region-b | 90,000 | 90 | 0.1% |

Scope-wide rate:

```text
(2,000 + 90) / (10,000 + 90,000)
= 2,090 / 100,000
= 2.09%
```

The simple average of the two rates is 10.05%, which is not the error rate across all 100,000 requests.

Both the global and per-region figures are valuable:

- 2.09% describes total requests across the combined scope.
- 20% shows region-a was heavily impacted.
- Region-a accounts for 10% of traffic in the table, though you cannot infer from that alone that exactly 10% of users were affected.

Looking only at the whole system can underestimate severity for one cohort. Looking only at the worst cohort can overstate impact across all customers.

Report both the overall picture and the affected cohort.

## 11. Use Latency to Describe Duration, Not Arbitrary Counts

p95 is a position in the duration distribution of the measured scope. Rising p95 shows the tail of the distribution shifted, but does not directly answer how many requests exceeded a specific business threshold.

Do not compute service-wide p95 by averaging per-host p95s. You need a proper distribution source. Datadog distributions support percentile aggregation over globally aggregated data per configuration. [Distributions](https://docs.datadoghq.com/metrics/distributions/).

Example:

```text
Investigation threshold: requests taking over 2 seconds.
Observed p95: 3 seconds.
```

From these two numbers alone you cannot compute the exact number of requests over two seconds. You need an over-threshold count or a distribution capable of appropriate queries.

For distributions with percentile functionality enabled, Datadog supports threshold queries to count values meeting a numeric condition. [Distribution Threshold Queries](https://docs.datadoghq.com/metrics/distributions/#threshold-queries).

Key condition: distribution sample units must match. If each request sends multiple different duration samples or only a subset of requests is measured, sample count does not automatically equal total requests.

## 12. Do Not Add Failed Requests and Slow Requests Without Knowing the Overlap

Suppose in the incident window:

```text
N = total requests.
E = failed requests.
S = requests slower than threshold.
I = requests that are both failed and slow.
```

Number of requests meeting at least one of the two conditions:

```text
Affected = E + S − I
```

This is a set calculation, not an automatic feature that merges arbitrary metrics.

If two separate counters do not report the intersection, an exact number cannot be computed. You can state a range:

```text
max(E, S) ≤ Affected ≤ min(N, E + S)
```

The condition for the range is that E and S both count unique requests within the same set N, without counting extra attempts or multiple samples per request.

Example with E = 4,200, S = 15,000, N = 120,000:

```text
At least 15,000 and at most 19,200 requests met one of the two conditions,
assuming compatible definitions and counting sets.
```

If a source measures the overlap I = 3,000:

```text
Affected = 4,200 + 15,000 − 3,000 = 16,200 requests.
```

Do not invent I by eyeballing two overlapping chart lines over time. You need instrumentation or an event source capable of classifying the same request.

## 13. Scenario: From Multiple Metrics to an Impact Window

The table below is illustrative data aggregated into clearly labeled five-minute intervals:

| UTC Interval | Requests | Errors | Slow over 2s | Both error and slow |
| --- | ---: | ---: | ---: | ---: |
| 09:00–09:05 | 60,000 | 120 | 600 | 40 |
| 09:05–09:10 | 60,000 | 2,400 | 9,000 | 1,800 |
| 09:10–09:15 | 60,000 | 1,800 | 6,000 | 1,200 |
| 09:15–09:20 | 60,000 | 120 | 600 | 40 |

Assume each column counts unique requests at the same measurement point and the classifier can identify overlap. In a real system, verify these conditions before calculating.

Calculate error rates:

```text
09:00–09:05: 120 / 60,000 = 0.2%
09:05–09:10: 2,400 / 60,000 = 4.0%
09:10–09:15: 1,800 / 60,000 = 3.0%
09:15–09:20: 120 / 60,000 = 0.2%
```

If the investigation convention picks the two buckets 09:05–09:15 as the clearly elevated symptom phase:

```text
Total requests = 120,000
Failed requests = 4,200
Slow requests = 15,000
Both failed and slow = 3,000

Requests failed or slow = 16,200
Rate in window = 16,200 / 120,000 = 13.5%
Error rate alone = 4,200 / 120,000 = 3.5%
```

Do not call 13.5% the percentage of users affected. It is a request rate per the table's definition.

Also do not call all 16,200 requests “errors caused by the incident” if baseline already had slow/failed requests. This is the total requests failing criteria within the selected window.

## 14. Distinguish Total Failures from Increase Over Baseline

In the table, baseline error rate is 0.2%. Assuming equivalent request mix and normal conditions, expected baseline errors across 120,000 requests can be estimated:

```text
120,000 × 0.2% = 240 errors
```

Observed increase above baseline estimate:

```text
4,200 − 240 = 3,960 errors
```

These three numbers have different meanings:

| Figure | Meaning |
| --- | --- |
| 4,200 | Total failed requests observed in window |
| 240 | Estimated baseline errors under stated assumptions |
| 3,960 | Increase over baseline estimate |

You cannot tag which exact 3,960 requests were caused by the incident from subtraction alone. This is an aggregate estimate, not a request-level causal classification.

If traffic shifted to a heavier endpoint or a different customer cohort, the 0.2% baseline may no longer apply. In that case, compute by cohort or state the limitation of the estimate.

In incident updates, you can report both total and excess:

> There were 4,200 failed requests in the 09:05–09:15 UTC window. Compared to a 0.2% baseline under the assumption of equivalent traffic mix, the excess errors are estimated at ~3,960. This does not yet determine cause per individual request.

## 15. Bound Timing Without Creating False Precision

From the five-minute table, we know two buckets had clearly elevated error rates. We cannot yet state the first failed request appeared at exactly 09:05:00 or all impact ended at exactly 09:15:00.

Reasons:

- A bucket can contain both healthy and unhealthy periods.
- Average values can hide a brief spike.
- When a bucket crosses a threshold does not equal when individual requests changed state.
- Data may be recorded when requests finish.
- Some metrics have different intervals or delays.

How to proceed:

1. Narrow the window around the boundaries.
2. Choose a resolution suited to the source.
3. Keep scope and definitions constant.
4. Check request count alongside error count to detect sparse data.
5. If higher precision is needed, cross-check logs/traces or business events.
6. Record observed timestamps along with precision.

Example initial conclusion:

```text
Per five-minute aggregated data, error levels rose clearly in the two buckets 09:05–09:15.
Detailed data around the start and end boundaries is needed to refine boundaries.
Do not treat these as exact timestamps of the first/last affected requests.
```

If a log later confirms the first timeout at 09:05:42, that is “the first timeout found in the query scope,” not automatically the first request across the entire system if log coverage is incomplete.

## 16. View Rates Alongside Traffic to Distinguish Impact Patterns

| Traffic | Error rate | What likely needs investigation |
| --- | --- | --- |
| Up | Up | Load or work mix may have changed |
| Stable | Up | Regression or dependency issue to examine |
| Down | Down | Users may be unable to reach the service or abandoning it |
| Sharp drop | No error points | Possible loss of traffic or telemetry |
| Up | Down | Rate looks nicer, but absolute error volume may still increase |

Example:

```text
Before: 100,000 requests, 1,000 errors → 1%.
After:  500,000 requests, 2,500 errors → 0.5%.
```

The rate dropped, yet failed request count grew. For customer support, absolute error volume still matters.

Conversely, going from 100,000 requests down to 100 requests and 0 errors is not enough to declare recovery. Check access paths, routing, and user outcomes.

A good graph set retains both numerator and denominator instead of showing only percentages.

## 17. Slice by Cohort to Pinpoint Impact Scope

After seeing service-wide variation, slice by relevant dimensions:

- Region or availability zone.
- Endpoint/operation.
- Version.
- Client type or access method.
- Dependency or routing.
- Feature flag if present in data.
- Appropriately defined business cohort.

Do not split every metric by every tag right away. Pick dimensions likely to differentiate impact scope.

A sequence:

```text
Whole service
→ region
→ endpoints within affected region
→ versions or code paths of that endpoint
```

At each step, keep the cohort's total and request count. A cohort with 1 error out of 2 requests hits 50% yet has a different magnitude than a cohort with 20,000 errors out of 100,000 requests.

If the request metric lacks a version tag, do not take version from another metric and align every point as if one-to-one. State which source supports cohort comparison.

Slicing also avoids mix effects: the overall rate can change due to cohort weighting even if each cohort's own rate stayed unchanged.

## 18. Affected Requests Do Not Equal Affected Users

Request-counting metrics usually do not retain user identity to count distinct users.

Example:

```text
One user retries 10 times, all 10 fail.
Ten different users each hit one error.
```

Both situations have 10 failed requests, yet different numbers of users.

Similarly:

- One request can serve multiple users in a batch task.
- One user can have multiple sessions or devices.
- One order can trigger multiple API calls.
- A client may retry automatically without the user noticing.
- A timeout can happen after the business action already succeeded.

If you need counts of affected users or orders, use a source with appropriate identity and counting semantics, such as business data, RUM, or logs processed per policy. State coverage and definitions clearly.

Do not add user ID or order ID as tags on every metric just to answer one investigation question. High-cardinality details usually belong in dedicated event sources; design based on need and cost.

If only request metrics are available, the valid conclusion is request scale, not converted automatically into user scale.

## 19. Distinguish Entry Requests, Internal Calls, and Retries

An order-placement journey may consist of:

```mermaid
flowchart LR
    U[Client] --> G[Gateway]
    G --> C[checkout-api]
    C --> I[inventory-api]
    C --> P[payment-api]
    C --> DB[(orders-db)]
```

The same journey can emit metrics across multiple layers.

If you sum errors across `checkout-api`, `inventory-api`, and `payment-api`, you can count a single incoming request multiple times. If the client retries, one user task generates multiple entry attempts.

Choose the measurement point by question:

| Question | Measurement point to inspect |
| --- | --- |
| How many incoming calls failed? | Defined entry point |
| Which dependency fails most? | Calls at the respective dependency |
| How many user tasks failed? | Business source with task as the unit |
| How much extra load did retries create? | Attempt counters with proper relationship |

When unique task counts are unavailable, report attempts. That remains a useful metric for load and potentially affected experience.

Do not divide dependency errors by gateway requests if a single gateway request can call the dependency multiple times. That ratio can exceed 100%—arithmetically valid, yet not meaning “percentage of failed requests” as readers might assume.

## 20. Asynchronous Tasks Require Two Related Windows

For background processing, a metric for “tasks completed in this minute” may belong to tasks started many minutes earlier.

Comparing:

```text
completed in 09:10–09:15 / started in 09:10–09:15
```

yields a throughput ratio between two streams in that window, not automatically the completion rate of the cohort started then.

To evaluate cohort outcomes, link started tasks to their final states and wait long enough to observe completion.

Metrics remain useful for narrowing down:

| Metric | Role |
| --- | --- |
| Arrivals | New incoming work |
| Completion rate | Observed processing capacity |
| Backlog | Work waiting per queue definition |
| Age of oldest item | Are older tasks getting stuck? |
| Failure/dead-letter | Subset not completing via normal path |
| Business completion | Relevant final outcome |

An API may stop erroring at 09:15 while old backlog continues causing impact until 09:27. The impact window for earlier users does not necessarily end with the request metric.

Record both scopes: new requests and backlogged tasks from the incident window.

## 21. Use Resources to Explain, Not to Replace Impact Measurement

CPU, memory, IO, and connection pools help form hypotheses. They do not directly count how many users had problems.

One cross-check:

```text
09:04: connection pool usage begins rising.
09:05: slow requests and errors rise.
09:06: retry rate rises.
09:07: CPU rises.
```

If data has sufficient resolution and shared scope, this sequence suggests CPU may be a consequence of retries rather than the initial trigger. Mechanism still needs verification.

However, if metrics have different collection intervals, do not assert strict ordering from a few seconds' difference between points.

Also, resource aggregates can hide a single element:

| Aggregate value | What can be hidden |
| --- | --- |
| Low average CPU | One core or container saturated |
| Plenty of host-wide memory | One container hitting its limit |
| Normal average pool | One instance exhausting connections |
| Total disk capacity available | One specific volume full or slow IO |
| Average queue dropping | One partition stuck |

Choose groupings matching architecture and question; avoid aggregating before understanding scope.

## 22. Missing Data and Interpolation Are Not Proof of Activity

Datadog provides mechanisms like `fill()` with linear, last, zero, or null, along with `default_zero()` for certain cases. They alter how gaps are displayed/handled without creating real observations. [Interpolation](https://docs.datadoghq.com/dashboards/functions/interpolation/).

When seeing a flat segment:

- Is there real data or filled values?
- Is the source still reporting?
- Did an instance stop reporting?
- Did a tag or metric name change?
- Does the query exclude a new version?
- Is a recent bucket still incomplete?

Do not use zero-fill to turn “unknown” into “zero errors.” For ratios, missing numerator or denominator can make results look healthy without basis.

Limitation recording template:

> During 09:12–09:14, the request metric lacked data from one group of instances. Full impact rate could not be computed for this segment. Current totals apply only to confirmed data.

This is better than an outwardly precise total that hides gaps.

If data arrives late, update the calculation once the window is complete and record when the figures were finalized.

## 23. Distinguish Real Fluctuations from Measurement Changes

A metric can change because of instrumentation:

- Moving the recording point from request start to request end.
- Changing error definitions.
- Beginning to count retries separately.
- Changing duration units.
- Adding or removing a traffic group.
- Renaming tags or service names.
- Changing collection agents or normalization.

For example, an error rate rising right when a new error type is added to the counter is not enough to conclude application quality dropped proportionally. Identify the definition change.

Conversely, a new measurement may expose pre-existing impact. Do not deny an issue just because a new metric line appeared.

Metric documentation should track definitions and instrumentation change dates. When comparing before/after across such a boundary, state which parts remain directly comparable and which do not.

Do not tweak graphs to make two periods look similarly shaped if units or semantics changed. Fixing measurement and explaining data are two actions that must remain explicit.

## 24. Write Conclusions with Units and Limitations

Example conclusion for the illustrative data:

```text
Scope:
checkout-api / prod / order creation operation.
Regions listed individually in the breakdown table.

Timing:
Five-minute aggregated data shows two buckets 09:05–09:15 with clearly elevated errors.
Using UTC. Request-level start/end timestamps not yet determined.

Request scale:
120,000 requests in selected window.
4,200 failed requests, 3.5% rate.
15,000 requests exceeded 2 seconds.
If overlap is confirmed as 3,000 requests,
16,200 requests failed or were slow, equivalent to 13.5%.

Versus baseline:
Baseline error rate 0.2%.
Estimated excess 3,960 errors under assumption of equivalent traffic mix.

Limitations:
Do not convert request count into user count.
Do not add dependency calls.
Cause not determined from metric correlation alone.
Earlier asynchronous tasks require a separate impact window.

Evidence:
Links to graphs with queries, filters, time ranges, and units.
Source confirming metric definitions and overlap if available.
```

If no overlap metric exists, replace the exact count with the range 15,000–19,200 requests under the stated conditions. Do not keep an illustrative figure as though it were real data.

A brief with accurate ranges and limitations is more trustworthy than an incorrect number that looks exact.

## 25. Transition to Logs, Traces, and Changes with Specific Questions

After metrics bound timing and cohort, you can expand:

| Finding from metrics | Next question |
| --- | --- |
| Region-a bad, region-b normal | What differs in routing, version, or dependencies? |
| Latency rose before errors | Which step are requests waiting on? |
| Errors rose while traffic stayed flat | Which error types account for the rise? |
| Inbound traffic dropped while users reported errors | Which measurement point do errors precede? |
| Backlog grew while API stayed green | What are background tasks waiting on? |
| Change occurred in only one version | Is there a mechanism explaining the difference? |

Keep window and scope constant when switching tools. If expanding, document why.

Aggregated metrics do not identify individual requests. Logs or traces can provide samples to inspect mechanisms, yet do not automatically replace counted totals—especially when sampling is present.

Changes occurring near an anomaly are investigation candidates. Two lines rising together is not enough to conclude one caused the other.

## 26. Exercise: Build an Impact Table from Data

Use learning data or a service you are permitted to observe. No real fault injection is needed to complete the exercise.

### Step 1: Choose Question and Scope

Record service, environment, operation, window, and failure definition. Choose request or task as the unit.

### Step 2: Inspect Metrics

Record type, unit, measurement point, tags, retries, and coverage. Identify which metric pairs can be combined.

### Step 3: Build the First Three Graphs

Traffic, error count/rate, and latency. Keep filters, window, and resolution aligned.

### Step 4: Bound Timing

Locate first/last buckets showing deviation per criteria. Record precision and why finer timestamps cannot yet be given.

### Step 5: Compute Scale

Calculate total requests and errors over the same window. If computing failed or slow, check whether overlap data exists or only a range can be stated.

### Step 6: Slice by Cohort

Pick a meaningful dimension like region or endpoint. Compare overall total and the affected cohort with clear denominators.

### Step 7: Check What Was Missed

Inspect missing data, retries, dependency calls, async tasks, and instrumentation changes.

### Step 8: Write Conclusion

Use the template of scope, timing, counts, rates, baseline, and limitations. Add one specific question requiring logs/traces to answer.

The exercise deliverable is a small set of graphs and an impact table that others can re-verify.

## 27. Inferences to Avoid

| Inference | Correction |
| --- | --- |
| “Impact started when the monitor alerted” | Separate source data from evaluation timing |
| “A graph point is an exact timestamp” | Record bucket and resolution |
| “CPU rising means users are affected” | Inspect requests and user outcomes |
| “Rate dropped means errors dropped” | Inspect both count and denominator |
| “Average of rates is total rate” | Compute from appropriate total numerator/denominator |
| “Average of p95s is system-wide p95” | Use distribution source with right scope |
| “Errors plus slow equals total impact” | Remove overlap or state range |
| “Failed requests equal affected users” | Use appropriate distinct identity source |
| “No points means zero errors” | Check freshness and gaps |
| “Summing errors across services gives total failed requests” | Pick a single measurement point, avoid multi-layer counting |
| “Completed/started in same minute is cohort completion rate” | Account for cohort linkage and processing duration |
| “Two metrics rising together implies causation” | Form hypothesis and verify mechanism |

Combining metrics achieves its goal when the team can describe timing and scale in the right units, with matching scope and appropriate certainty. Those figures create a clear starting point for detailed investigation, recovery assessment, and documenting actual impact.
