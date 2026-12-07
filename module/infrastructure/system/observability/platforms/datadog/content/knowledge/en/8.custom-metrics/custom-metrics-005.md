# Choosing Count, Gauge, Histogram, or Distribution with Accurate Semantics

A metric named `checkout_duration` can still be sent wrong if individual request durations are summed like event counts. A queued-jobs metric is also wrong if reading the same value repeatedly is counted as new jobs arriving. A clear name helps only when the submission type and aggregation preserve the source meaning.

This lesson shows how to choose between **count**, **gauge**, **histogram**, and **distribution** based on the operational question. We use a checkout service as an example and determine what remains analyzable after data has been aggregated.

In this lesson, "count" primarily refers to incremental event-count semantics. The submission type and the type seen in Datadog also depend on the ingestion channel. For example, a DogStatsD counter can be normalized into a rate; that is a pipeline detail to read properly, not a reason to change the metric's meaning.

## 1. Learning Objectives

After this lesson, you will be able to:

- Choose a data type from the question rather than from variable names in code.
- Separate new event counts from point-in-time state values.
- Distinguish a source cumulative counter from an increment to emit.
- Choose histogram or distribution according to the required aggregation scope.
- Keep units, measurement boundaries, and covered event sets consistent.
- Identify data lost after aggregation and query limitations.
- Design a small verification test before putting a metric into dashboards or monitors.

You should know that metrics can be sent via Agent, DogStatsD, or API, and that each channel has its own rules.

## 2. Start with an Answerable Question

Before picking a type, write the question as a concrete sentence:

```text
In production, how many times per minute does the checkout service complete?

How many requests are currently in flight?

How is checkout latency distributed?

What is the service-wide p95 latency across multiple instances?
```

These four questions may draw from the same application source yet require different data.

If the question is "which request failed and why?", aggregated metrics can help narrow scope, but you typically need logs or traces to investigate individual executions. Do not turn every request ID into a metric tag as a substitute for detailed data.

## 3. Semantic Type Selection Table

| Question about the source | Type to consider | Examples | What must stay clear |
| --- | --- | --- | --- |
| How many new events occurred? | Count or matching counter mechanism | Completed requests, failed jobs | Event boundary, increment, and time representation |
| What is the current value? | Gauge | Queue depth, memory used, active connections | Unit, point in time, and source set |
| What are the local-context observation statistics? | Histogram per collection mechanism | Operation duration at each Agent | Aggregated outputs and merge limitations |
| Need distribution and percentiles across multiple sources by relevant tags? | Distribution | Service-wide latency | Aggregation mechanism, supported percentiles, and usage |

The table does not mean every duration metric must use the same type. If you only need the duration of the most recent job run, a gauge can make sense. If you want to analyze every execution, keeping only the last value will not suffice.

## 4. Count: Measuring Incremental Events

Count fits when each emission represents a number of newly occurred events as defined.

DogStatsD example:

```text
lab.checkout.completed:1|c|#env:lab,service:checkout-api,result:success
```

This line states that one more successful completion occurred. If a batch completes five jobs of the same type, a corresponding increment can represent that count under the mechanism used.

### Define the Event Before Counting

A checkout can have multiple milestones:

- Receiving the initial request.
- Attempting a payment call.
- Retrying the payment call.
- Creating the completed order.
- Returning the result to the user.

Counting each payment attempt differs from counting logically completed checkouts. If one order has three attempts, an attempts metric may increment by three; a logical-outcome metric requires a different definition.

The metric name and documentation must state which milestone is being counted. Do not name everything `requests` and use it as the denominator for every ratio.

### Count in Code vs. Rate on Charts

A DogStatsD counter can be summed over a window and normalized per second. If 50 event increments are received in 10 seconds, the corresponding rate in a simple model is 5 events/second.

When you need a total over a window, use a query suited to the metric type and rollup. Do not read a rate value of 5 as if only five events occurred in the whole interval.

### Cumulative Counters Need Separate Handling

A source reporting `total_completed=10,000` since startup does not mean 10,000 new events happened on the current read.

The collector must handle deltas, timing, and resets appropriately. Do not send every cumulative snapshot as a new increment. Use an integration capability or client verified for that source type.

## 5. Gauge: Measuring Point-in-Time State

Gauge fits quantities that can go up and down and have meaning at a moment in time.

Examples:

```text
lab.checkout.in_flight:7|g|#env:lab,service:checkout-api
lab.checkout.queue_depth:12|g|#env:lab,service:checkout-worker
lab.checkout.memory_used_bytes:104857600|g|#env:lab,service:checkout-api
```

`queue_depth=12` means the item count at that measurement was 12. Three consecutive reads of 12 do not prove 36 new jobs arrived.

### Absolute Values vs. Relative Changes

Some clients or gauge mechanisms support relative updates. If state is built from increment/decrement messages, losing one message can cause the reconstructed state to drift.

For quantities like in-flight counts, consider emitting absolute snapshots from a reliable state source. The choice must match your code's concurrency and client behavior; do not let the telemetry path become a drift-prone shadow copy of state without reconciliation.

### Summing vs. Averaging Gauges Depends on the Question

If each instance tracks its own in-flight requests and those sets do not overlap, summing can answer the group's total in-flight count. Averaging answers the mean per observed instance.

If the same global queue is read by multiple Agents, summing their values can double-count. The gauge type does not automatically guarantee that sources are independent.

### Missing Is Not Zero

A gauge with no samples does not mean the value is 0. It may mean lost collection, delayed data, or a source not emitting on the expected cadence.

Do not fill in zero just to keep a chart continuous if doing so makes a queue or resource appear to drop while the collector is broken.

## 6. Histogram: Observations for Local Statistics

A DogStatsD histogram receives observations within a context and produces configured aggregate outputs.

Example:

```text
lab.checkout.duration_local_ms:230|h|#env:lab,service:checkout-api,route:create_order
```

230 is one latency observation, not 230 events. After multiple observations, metrics such as average, max, count, or configured percentiles may appear.

### When Histogram Makes Sense

- Statistics are needed per source or Agent.
- Your workflow uses those aggregated outputs in a verifiable way.
- The question does not require recovering raw observations or merging local percentiles into a global percentile.

The list of emitted metrics and their representation depend on configuration. The `.count` portion relates to observation count and may carry rate semantics in the pipeline; it is not total duration.

### An Aggregated Histogram Has Limits

If only each Agent's average, max, and p95 remain, you do not have the full set of observations to compute other percentiles or inspect individual requests.

Do not rename a p95 metric to a distribution hoping to recover lost data. The collection decision must be made before information is aggregated away.

### The Name "Histogram" Can Refer to Different Models

A DogStatsD histogram, a bucketed histogram from another source, and a distribution structure can have different aggregation paths. Do not assume that sharing the word "histogram" makes every query and merge operation equivalent.

## 7. Distribution: When the Question Needs Distribution Across Multiple Sources

Distribution fits when observations need to be aggregated across supported sources and tag sets, especially for service-wide percentiles.

DogStatsD example:

```text
lab.checkout.duration_global_ms:230|d|#env:lab,service:checkout-api,route:create_order
```

This illustrates choosing a submission type for an aggregation goal. In real deployments, choose one clear metric contract; do not default to emitting every observation to both a histogram and a distribution without both a clear need and budget.

### What to Verify

- What scope of sources and tags needs to be aggregated?
- Which statistics and percentiles are supported or configured?
- Do the mechanism's accuracy or representation traits fit the need?
- How are usage and cost calculated for actual data?

Distribution does not mean every raw observation is stored as a record with a request ID. It supports distribution aggregations via product mechanisms and does not replace logs or traces of individual executions.

### You Cannot Fix Cardinality by Changing Metric Type

If each observation carries a distinct `request_id` tag, a distribution can still split into massive numbers of contexts. Choosing stable dimensions is a separate decision from choosing data type.

## 8. Why Not Average Per-Instance P95 Values?

Suppose:

- Instance A has 100 requests, each around 50 ms.
- Instance B has 2 requests, each around 1,000 ms.

Local p95 is near 50 ms on A and 1,000 ms on B. The average of the two p95s is 525 ms.

Across all 102 requests, most take around 50 ms. The global p95 in this example is near 50 ms, not 525 ms.

Even average latency requires weighting:

```text
(100 × 50 + 2 × 1,000) / 102 ≈ 68.6 ms
```

An unweighted average of two local averages yields 525 ms, which answers a different question.

If the goal is service-wide p95, you need a collection method that can merge distributions properly. If the goal is finding the instance with the highest p95, per-instance statistics can still be useful. Choose data based on the question, not a single preference for one type.

## 9. Designing a Metric Set for Checkout

Suppose operations needs visibility into traffic, waiting state, and latency.

| Proposed metric | Semantics | Type to consider | Useful tags |
| --- | --- | --- | --- |
| `checkout.completed` | Number of finished processing attempts per definition | Count/counter | `env`, `service`, `result`, normalized route |
| `checkout.in_flight` | Number currently processing at measurement time | Gauge | `env`, `service`, appropriate execution source |
| `checkout.queue_depth` | Number of items waiting in the specified queue | Gauge | `env`, `service`, stable queue name |
| `checkout.duration_ms` | Duration of each execution in the defined set | Histogram or distribution as needed | `env`, `service`, route, finite outcome |
| `checkout.dependency_attempts` | Number of dependency call attempts | Count/counter | Dependency, outcome, and environment |

Not every metric needs every tag. `queue_depth` does not inherently need an HTTP route; `dependency_attempts` does not automatically equal completed checkouts.

### Define Error Outcomes Consistently

If a checkout error rate is needed, numerator and denominator must describe the same work set and window. One design is counting completions labeled with finite outcomes, then aggregating as needed.

Do not divide failed retry attempts by completed checkouts and call it the checkout failure rate. The event units are different.

### Latency Measurement Must Cover the Right Set

Document whether the timer or distribution includes failed, timed-out, and canceled requests. If recorded only on the success path, its p95 describes only the recorded successes.

Place the emission point at the appropriate completion milestone. Do not measure only up to enqueueing and name it background processing completion time.

## 10. Units Are Part of the Data Contract

| Quantity | Example unit |
| --- | --- |
| Events | Occurrences or count in window, or per-second rate after transformation |
| Queue depth | Items |
| Memory | Bytes |
| Duration | Milliseconds or seconds, chosen consistently |

A distribution does not know whether `0.2` means seconds or milliseconds just from developer intent. Client, conversions, name, and metadata must agree.

Do not put measured values into tags:

```text
duration_ms:230
queue_depth:12
```

If they become dynamic tag dimensions instead of metric values, combinations can explode and you have broken the data model.

Tags describe the observation set; the metric value holds the measured quantity.

## 11. Questions a Single Type Cannot Answer Alone

| Data retained | Question that may still lack information |
| --- | --- |
| Total request counter | Which specific request failed and why? |
| Gauge of latest duration | What is the p95 across all requests? |
| Queue depth gauge | How many items arrived and departed during the interval? |
| Local p95 per Agent | What is the merged p95 across all requests? |
| Latency distribution | What are the logs and exact execution path of a slow request? |

No single metric replaces every data signal. Metrics quantify and narrow scope; logs and traces add events and execution structure when collected properly.

If you need the percentage of requests meeting a latency threshold, verify whether the data mechanism directly supports that question. A single p95 value does not supply exact counts at every threshold you may want.

## 12. Verify with a Small Dataset

Pick a dedicated lab metric name, keep tags finite, and record timestamps. An input set might include:

```text
Completions:
3 succeeded, 1 failed.

Queue depth across reads:
8, 5, 3.

Duration observations:
100 ms, 120 ms, 140 ms, 800 ms.
```

Conceptual expectations:

- The completion counter describes four events with corresponding outcomes.
- The `queue_depth` gauge describes state over time, not a sum of 16 new jobs.
- The duration set has four observations, a mean of 290 ms, and a max of 800 ms.
- A gauge keeping only the final duration in a collection mechanism is insufficient to represent the distribution.

UI results are also subject to flush windows, rollups, intake timing, and query settings. Match the right window rather than expecting every payload to land in a single chart point.

### Inspect at Three Layers

1. **Source:** does code emit at the right boundary, type, and unit?
2. **Agent or collector:** does it receive and process with the expected mechanism?
3. **Datadog:** do type, tags, unit, and query answer the right question?

Do not merely see that a metric exists and assume its semantics are correct.

## 13. Common Mistakes and Design Fixes

### Sending a Snapshot as a Counter

The source returns a cumulative total or current value, yet the caller sends it as an increment. Fix by using a mechanism suited to the source or choosing a gauge when it is truly instantaneous state.

### Sending Latency as a Gauge and Computing P95

Observations not retained cannot be reconstructed by querying. Switch to an appropriate collection type for new data and document historical limits.

### Summing Time by Adding Spans or Metrics of Differing Scope

Operations may be nested or run concurrently. Total CPU, total job time, and user wait time are distinct quantities.

### Using Local Histograms for a Merged Percentile

Check whether enough data remains to merge. If not, redesign the collection type instead of averaging percentiles.

### Using a Distribution Hoping to Find Individual Requests

Distributions serve aggregation. Add traces or logs with matching context if detailed investigation is needed, while evaluating sampling, access, and retention.

### Choosing a Type Only to Reduce Cost

A type that is cheaper in some circumstance yet fails to answer the question can produce useless data. Select the set of questions to preserve, then optimize tags, scope, cadence, and collection type based on evidence.

## 14. Changing Type Is a Data Contract Change

Before changing a type, inventory dashboards, monitors, APIs, and docs using the metric. Understand whether they expect counts, rates, state, or percentiles.

Do not leave multiple sources emitting the same metric name with conflicting semantics. If migration is necessary, plan a new name or clear transition phase and record the change milestone.

Old data does not retroactively regain lost observations. A continuous line across a deployment date does not prove both sides share the same meaning.

After the change, check:

- New data and recognized types.
- Units and aggregation behavior.
- Derived metrics, if any.
- Tag combination count and usage.
- Monitor behavior with data, zero, and missing data.

Do not arbitrarily tweak metadata to mask a misbehaving source. Fix where data is created or transformed, then verify end-to-end.

## 15. Cardinality and Usage Must Be Assessed Separately

Metric type and dimensionality are related but distinct decisions.

A counter with a `request_id` tag can generate huge series counts. A histogram can emit multiple aggregated metrics. Distribution has its own usage model and percentile configuration.

Do not estimate billing solely from the number of metric calls or metric names in code. Use product-specific usage reporting and representative data to evaluate.

Keep the dimensions needed for decisions: environment, service, version when needed, operation type, and stable outcomes. Per-user or per-transaction details belong in storage with appropriate access controls, not as default tags on every metric.

Telemetry is also not automatically a complete transaction accounting ledger. If a business figure requires exactness and guaranteed retention, establish a dedicated source of truth and reconciliation process.

## 16. Metric Contract Template

```text
Metric name:
Owner:
Operational question:

Source and emission boundary:
Quantity: increment / state / distribution observation
Submission type and channel:
Expected pipeline transformations:
Type and unit in Datadog:

Covered event set:
Handling of errors, timeouts, and resets:
Allowed tags and expected cardinality:
Aggregation scope to support:

Dependent queries / monitors:
Small test and expected results:
Remaining data limitations:
```

This template is not a metric submission schema. It helps code authors and operators agree on what a number means before using it to make decisions.

## 17. Thought Exercise

Choose the type and explain for each need:

1. Number of emails sent successfully in each interval.
2. Number of emails waiting in the queue at measurement time.
3. Completion time of each email to inspect worker-wide p95.
4. Duration of the most recent job run, when the question only needs the latest value.
5. Number of retries, separated from logically completed emails.
6. Total jobs reported by the source since process startup.
7. Local latency statistics currently available at each Agent.
8. Which operation made one specific request slow.

For each item, also specify unit, measurement boundary, needed tags, and one data limitation. Item 8 should identify the need for traces or supplemental detailed data rather than trying to solve it with `request_id` tags across metrics.

Your answer meets the standard when it avoids confusing state with events, preserves global vs. local scope, and does not average percentiles in place of distribution data.

## 18. Self-Check

1. Why should you write the operational question before choosing a type?
2. How does a count differ from a cumulative snapshot and a gauge?
3. When does summing gauges make sense and when can it double-count?
4. What forms of information does a DogStatsD histogram retain depending on configuration?
5. Which aggregation needs does a distribution fit, and what data does it not replace?
6. Why must success, error, and completion boundaries be defined?
7. Can lost observations be recovered by changing type or querying differently?
8. Which dependencies must be checked before changing a type?
9. How do cardinality and metric type affect usage in two different ways?

Answer in terms of source, value meaning, submission type, and required aggregation. When those four parts align, custom metrics can support investigation and alerting while keeping data accuracy and limitations clear.