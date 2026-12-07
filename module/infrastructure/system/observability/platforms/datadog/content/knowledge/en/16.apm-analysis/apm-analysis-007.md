# Aggregating Spans by Attributes and Building Analytics

A trace helps understand the execution path of a single piece of work. When you need to know which versions, regions, or operation types concentrate those cases, you need to aggregate many spans into groups and statistics.

In Datadog Trace Explorer and corresponding APM analytics capabilities, users can select a span set, group by attributes, and compute supported quantities. Results are meaningful when the unit of observation, input set, and aggregation method are clearly defined.

This lesson uses a synthetic checkout span set to design analytics that can be verified by hand. Exact field names, visualization types, group limits, and available calculations must be confirmed in an actual account.

## 1. From individual spans to group analytics

A model:

```text
Query selects spans
  → group by attribute
  → compute counts or value statistics
  → present as timeseries/table/distribution
  → open representative spans/traces to verify
```

| Component | Question |
| --- | --- |
| Input set | Which spans qualify to enter the analysis? |
| Unit of observation | Does each span represent a request, attempt, query, or business step? |
| Grouping attribute | Do you want to compare version, region, resource, or outcome? |
| Measure | Count, duration, numeric value, or which formula? |
| Time | What do the window and buckets represent? |
| Representativeness | Can this set describe all traffic or only retained data? |

Group by changes how data is sliced; it does not turn a child span into a request or add spans missing from the set.

## 2. Choose the span unit before counting

One request can generate:

```text
HTTP request span
└─ Checkout business span
   ├─ Payment attempt 1
   ├─ Payment attempt 2
   └─ Database query
```

Counting all spans of a service answers how many operations were recorded in the selected set, not automatically the number of requests.

If you want to compare checkout outcomes, select the operation/span name of the business unit. If you want to compare attempts, select the corresponding attempt spans and keep result labels aligned with that unit.

### 2.1. Global trace root is not every inbound request

A trace can start in the frontend and flow through checkout. The span entering checkout is not the global root, yet it is still a checkout request per instrumentation.

Do not pick root intuitively and call that count the traffic of every service in the trace.

### 2.2. Filters must describe the same unit

An illustrative query for a custom lab operation:

```text
service:learning-checkout-api env:lab operation_name:"checkout.submit"
```

It only fits if that operation is actually emitted and each span corresponds to one checkout unit per contract. If the source uses another name, inspect actual data before analyzing.

Do not use failing child spans as the numerator with checkout spans as the denominator and call that the checkout failure rate.

## 3. Identify the available dataset

Spans can pass through multiple layers:

```mermaid
flowchart LR
    A[Instrumentation creates spans] --> B[Pre-intake selection/collection if any]
    B --> C[Ingested spans]
    C --> D[Policies governing query availability]
    D --> Q[Query selects analysis set]
    Q --> G[Grouping and statistics]
```

The queried set can be subject to retention periods, permissions, modes/datasets, and product limits. Some analytics capabilities may use recent data under mechanisms different from historical search.

You need to know:

- Organization/site and access identity.
- Time range and timezone.
- Which span set is being queried.
- Pre- or post-intake sampling or data selection.
- Whether statistics carry approximation/limit notices to read.

APM metrics/statistics can be generated along a separate path. Counts from span analytics are not automatically equivalent to total traffic described by those metrics.

## 4. Illustrative dataset calculable by hand

Suppose six spans share the operation `checkout.submit`, in the lab environment, each span representing one checkout with an outcome per contract:

| Span | Version | Region | Outcome | Duration |
| --- | --- | --- | --- | --- |
| S1 | `v1` | `region-1` | `success` | 100 ms |
| S2 | `v1` | `region-1` | `success` | 150 ms |
| S3 | `v1` | `region-1` | `technical_error` | 1,200 ms |
| S4 | `v2` | `region-1` | `success` | 200 ms |
| S5 | `v2` | `region-1` | `technical_error` | 1,500 ms |
| S6 | `v2` | `region-2` | `success` | 250 ms |

In this example, `technical_error` spans are also recognized as errors by instrumentation under the same contract. On real sources, check both outcome and error status instead of assuming they always mean the same thing.

Whole set:

```text
Span count = 6
Total duration = 3,400 ms
Average duration = 3,400 / 6 ≈ 566.67 ms
Count technical_error = 2
Rate in illustrative set = 2 / 6 ≈ 33.33%
```

Six cases are enough to practice the math, not enough to draw durable statistical conclusions about a production system.

## 5. Group by categorical attributes

### 5.1. By version

| Version | Span count | Error spans | Average duration |
| --- | --- | --- | --- |
| `v1` | 3 | 1 | Approx. 483.33 ms |
| `v2` | 3 | 1 | 650 ms |

`v2` has a higher average in the set, yet that is insufficient to conclude `v2` code is slower. Check request mix, data volume, placement, warm-up, and sample count.

### 5.2. By region

| Region | Span count | Error spans | Average duration |
| --- | --- | --- | --- |
| `region-1` | 5 | 2 | 630 ms |
| `region-2` | 1 | 0 | 250 ms |

`region-2` has only one observation. Placing sample counts next to latency avoids comparing two groups as if they carry equal certainty.

### 5.3. By combination of version and region

Three combinations actually appear:

```text
v1, region-1
v2, region-1
v2, region-2
```

There is no `v1, region-2` in the data. An absent group is not automatically a source that measured 0 or proof of zero real traffic outside the queried set.

### 5.4. Attributes can be missing

Part of spans missing `region` can prevent grouped views from covering what users assume. How missing groups appear depends on query capabilities.

Check the field on sample spans, compare present/missing counts via supported analytics, and note limits. Do not fill in a default region without basis.

## 6. Choose aggregation measures

| Measure | Question answered | Limitation |
| --- | --- | --- |
| Count spans | How many matching spans are in the analysis set? | Not automatically unique requests or traces |
| Average duration | What is the mean duration of selected observations? | Can hide the tail and be skewed by composition |
| Min/Max duration | Bounds within the observed set? | One outlier does not describe the whole group |
| Percentile duration | Quantile threshold per supported mechanism? | Needs sufficient samples and representative set |
| Sum numeric attribute | Total of an additive quantity across valid spans? | Must share units and avoid double-counting |
| Distinct/unique if supported | How many distinct identifier values per definition? | May have specific semantics/approximations; not derived from plain count |

### 6.1. Sum of durations is not real system time

Many spans can run in parallel or nested. Total duration can represent the sum of recorded operation durations in the set, not elapsed wall-clock time or CPU time.

Label clearly if using this statistic. To understand single-request latency, open a timeline; to understand CPU, use appropriate resource/profile sources.

### 6.2. Numeric attributes need schema and units

An attribute `cart.item_count` can be the operation's item count. `customer_id`, even if numeric in form, is an identifier, not a quantity to average.

If custom duration is sometimes a string, sometimes numeric, or mixes milliseconds/seconds, a shared measure can drop samples or become meaningless.

Creating analytics metadata does not replace fixing/parsing the source data type.

## 7. Do not arbitrarily average group averages

In the example, the two regions have averages of 630 and 250 ms. The average of those two results is:

```text
(630 + 250) / 2 = 440 ms
```

The average across all six spans is 566.67 ms because `region-1` has five observations while `region-2` has one.

With matching counts from the same set and window, you can combine averages using weights:

```text
(630 × 5 + 250 × 1) / (5 + 1) ≈ 566.67 ms
```

The first two calculations answer different questions: the unweighted mean of two groups vs. the mean across observations.

### Percentiles do not combine by averaging

Knowing each region's p95 is not enough to average them into an overall p95. You need distribution data or computation across the combined set.

Even a weighted average of p95s does not reconstruct the original distribution. Do not use an arithmetically valid formula to change the meaning of a percentile.

## 8. Compute rates on the same unit and scope

In the illustrative set:

```text
technical_error_ratio =
    count checkout spans technical_error / count all selected checkout spans
```

For `region-1` it is 2/5 = 40%; for `region-2` it is 0/1 = 0%. The mean of those two rates is 20%, different from 2/6 ≈ 33.33% for the combined set.

If an overall rate is needed, sum appropriate numerators and denominators before dividing. Do not take an unweighted average of rates from groups with different sample sizes.

### 8.1. Numerator must be a subset with the same meaning

If error status only lives on child spans, do not pair them with a parent-span denominator and call that the parent failure rate. Check final outcome, retries, and operation boundaries.

### 8.2. Filtering errors upfront can lose the denominator

A query selecting only `status:error` can inspect the error group. Taking that query's count as the whole population cannot give the error rate of all checkouts.

Use two sets with matching scope, unit, grouping/time, differing only in the error condition when formula capabilities support it. Verify each query separately before dividing.

### 8.3. Zero or missing denominator

Having no spans in the available set differs from a source recording 100 requests and 0 errors. Design states for insufficient data, permissions/retention, and source health.

Filling in 0 does not verify the source is still active or that sampling kept enough data.

## 9. Filtering before aggregation changes the question

If you select spans with duration over 500 ms in the dataset, only S3 and S5 remain. Both are `technical_error` in the example.

The resulting error share of the slow set is 100%, not the error rate of all checkouts. Average duration also describes only observations above the threshold.

```mermaid
flowchart LR
    A[Available span set] --> F[Filter service/operation/time and conditions]
    F --> G[Group by attribute]
    G --> M[Compute statistics]
    M --> R[Results only for the selected set]
```

When switching from detailed search to overview analytics, check what filters remain active in the UI. A duration threshold used for debugging can accidentally leave an analytics dashboard showing only outliers.

## 10. Aggregating over time

A whole-window table and a bucketed timeseries can answer different questions.

| Form | Question |
| --- | --- |
| Single count for window | How many matching spans occurred in the range? |
| Count per bucket | How do observations change over time intervals? |
| Average duration per bucket | How does the selected set's duration change per interval? |
| Percentile per bucket | How does the tail of each time slice fluctuate? |

Understand which timestamp the system uses for spans/queries and how late-arriving data is handled. Do not assume every bucket represents completed events under the exact same definition as another business metric.

### 10.1. Count is not automatically rate

If there are 60 spans in one minute, the bucket number 60 is not automatically 60 spans/second. Pick representation and units per query capabilities, keeping bucket length explicit.

### 10.2. Averaging buckets can skew results

One minute has 1 span and another minute has 1,000 spans. An unweighted average of those two averages is not the average of 1,001 observations.

Similarly, averaging p95 points over time does not produce the p95 of the whole window.

### 10.3. Changing the window changes results

Long windows can mix deployments or different traffic types; wide buckets can blur short spikes. Record timing configuration when saving/sharing analytics.

## 11. Choose the visualization format for the question

### Table or Top list

Useful when comparing version/region/resource. Place counts beside latency and pick clear sort criteria.

Top by error count differs from Top by error ratio or p95. Do not sum only the limited visible groups and call that the entire set.

### Timeseries

Useful for finding when a change started and correlating deployments/load. Keep the same scope when pivoting to representative traces.

### Distribution

When analytics capabilities support it, helps view fast/slow clusters rather than a single average. Must understand sample count and dataset.

### Drill-down

After a group stands out, open spans/traces in that group to inspect mechanisms. A group statistic does not prove cause on its own.

You do not need every display format. Pick the format that makes the decision easiest to verify.

## 12. Process for creating an analysis in Datadog

1. Write the question and unit of observation.
2. Select time/dataset/permission scope.
3. Build a basic query by service/env, then choose operation/resource.
4. Open a few spans to verify fields and types.
5. Choose count or a supported measure/statistic.
6. Add one meaningful grouping dimension before expanding to multiple dimensions.
7. Check sample counts, missing groups, and display limits.
8. Cross-check a small slice by hand or fixture.
9. Open representative traces to test hypotheses.
10. Save/share the query, timeframe, and result definitions if needed per product capabilities.

### Example question

"In the available lab checkout spans set, how do duration and `technical_error` ratio differ across versions?"

This question intentionally notes the input-set limit. If the goal is all production traffic, you need a source and sizing method appropriate to that goal.

## 13. Conditions for comparing groups

### Version

Check request mix, warm-up, cache, traffic, and resources. A new group with little data does not carry the same certainty as a long-running group.

### Region or cluster

Can differ in capacity, dependencies, or network distance. Keep scope and metadata accurate; do not assign the collector's region as the service's region.

### Resource

Reporting tasks and fast-response endpoints have different targets. Highest raw duration does not automatically dictate priority.

### Outcome

Error groups can stretch due to timeouts or shorten due to fail-fast. Comparing duration must be read alongside outcome; lower latency with higher errors is not automatically an improvement.

### Data selection scope

If errors/slow spans are preferentially retained, queried set ratios and distributions can differ from actual traffic. Do not compensate with an ungrounded general multiplier.

## 14. Cardinality and group limits

Adding many group-by dimensions creates many combinations, even if only a few groups are displayed. Request IDs, full URLs with unique IDs, or free-form messages are usually unsuitable for overview tables.

Pick stable categories like outcome, normalized route, or a bounded workflow class. Keep detailed identifiers for targeted single-case lookup when purposeful and authorized.

Query/Top N limits can affect visible groups. Read availability notices and use appropriate aggregate queries when full scope is needed.

Removing a group by does not automatically reduce collected spans or source metadata cardinality. Optimizing analytics and optimizing collection happen at different stages.

## 15. Ad hoc analytics differs from generating metrics from spans

An analytics table in Explorer answers a query over the currently available set. Creating custom metrics from spans is a configuration generating new data per product capabilities, with its own input set, tags, and lifecycle.

Do not assume saving a view automatically emits long-term metrics. Conversely, an already created metric may not use the exact detailed set Explorer still searches at a later time.

If turning an analysis into a metric or monitor, state clearly:

- Span unit and selection conditions.
- Where sampling/data selection applies.
- Metric type/aggregation and units.
- Which fields become tags.
- Missing data and query limits.
- Owner and usage to monitor.

An attribute with many values should not be placed into every metric just because it was useful for drill-down.

## 16. State conclusions with appropriate certainty

A conclusion might read:

```text
In the available checkout spans set for the test window, v2 has a higher
average than v1. v2 also has a different region group with only one observation,
so there is insufficient evidence to blame code for the difference. Error spans have
high duration in the fixture. We need to compare request types, increase representative
observations, and open traces to check wait segments before concluding.
```

Conclusions do not all need to be long, but must separate numbers, scope, and hypotheses. A table with many decimal places does not increase the representativeness of six observations.

## 17. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Calling count of all spans requests | Wrong unit of observation | Choose matching operation/source constraints |
| Querying only errors then computing rate on that same set | Missing denominator | Total and error sets share scope/unit |
| Averaging group averages/ratios arbitrarily | Wrong weighting | Keep counts or proper numerators/denominators |
| Averaging p95s to aggregate | No longer a valid percentile | Compute from appropriate set/distribution |
| Treating numeric ID as a measure | Meaningless arithmetic | Select by data meaning |
| Calling sum of durations CPU/wall time | Counting overlap/nesting | Use proper measurement source and statistic name |
| Treating missing group as 0 | Overlooking metadata or sources | Check missing data |
| Treating Top N as the whole set | Totals omit groups | Verify limits and full set |
| Treating a saved view as creating a metric | Lacking expected long-term data | Distinguish analytics from metric config |

## 18. Lab exercise: aggregating by attributes

In a lab set or with authorized data:

1. Define one span unit and select an appropriate query.
2. Record time/dataset scope and sampling/retention limits.
3. Choose one categorical attribute and one meaningful numeric measure.
4. Produce count alongside average/max or percentile as supported.
5. Group by version/region, keeping sample counts beside results.
6. Verify a small group by hand.
7. Show how the mean of two group averages differs from the overall average when weights differ.
8. Compute a rate from same-unit numerator/denominator.
9. Try adding a duration filter and explain how the question changed.
10. Open representative spans and write a scoped conclusion with next verification steps.

This lesson is complete when you can explain which spans every number comes from and how grouping/calculation affected the result. Span aggregation in Datadog APM helps surface areas worth investigating when paired with unit contracts, representativeness checks, and reading concrete traces.
