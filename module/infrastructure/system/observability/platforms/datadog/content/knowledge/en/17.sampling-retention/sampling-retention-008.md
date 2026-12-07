# Trace Metrics, Span-Based Metrics, and the Impact of Sampling

A service page reports 10,000 requests in an interval, while searching traces shows only a small fraction. After lowering ingestion sampling, a custom metric generated from spans drops noticeably while the service's request rate stays near its previous level. Both phenomena can be consistent with the design because those figures are produced from different datasets.

In Datadog APM, you must distinguish **standard trace metrics from supported APM flows**, **span-based metrics configured from ingested spans**, and **direct counts of the span set being searched**. They do not automatically share the same denominator or the same relationship to sampling.

This lesson explains where metrics are generated, data scopes, and how to reconcile them. Specific details must be checked against the tracer, Agent, OpenTelemetry path if any, and product versions in use. Do not treat the label "APM metric" as a guarantee that all sources share identical coverage.

## 1. Learning objectives

After this lesson, you can:

- Distinguish sources of trace metrics, span-based metrics, and search counts.
- Explain why lowering trace ingestion may not reduce standard trace metrics proportionally.
- Identify cases where sampling occurs before the statistics generation point and changes coverage.
- Correctly interpret units for hits, errors, span counts, and duration.
- Distinguish ingestion sampling from indexed retention.
- Evaluate bias, small sample sizes, and the limits of scaling up inversely by rate.
- Design metrics from spans with bounded tags and verify using known workloads.

You should understand that one request can generate multiple spans and retained traces are a policy-selected set, not automatically all application activity.

## 2. Start with the question: where is the metric generated?

A conceptual diagram:

```mermaid
flowchart TD
    A[Instrumented application operation] --> B[Collect span info and statistics along APM flow]
    B --> C[Standard trace metrics per supported mechanism]
    B --> D[Export decision / ingestion sampling]
    D --> E[Spans ingested into Datadog]
    E --> F[Span-based metrics per configured query]
    E --> G[Select spans to index]
    G --> H[Search retained indexed set]
```

The diagram illustrates that statistics can have a separate branch before raw trace retention decisions. It does not assert that every SDK or collector implements this exact topology.

### Rule for reading sampling impact

```text
Sampling occurs before the metric generation point
→ the metric may only receive the post-sampling portion of data,
  unless an explicitly designed stats or adjustment mechanism exists.

Sampling or retention occurs after the metric generation point
→ does not automatically deprive earlier metric generation of input.
```

To know whether a number represents all activity, you must identify that point rather than just looking at the metric name.

## 3. Standard trace metrics in the Datadog APM flow

Standard trace metrics are APM statistics serving traffic, errors, and latency for operations within the system's measured scope. You may encounter names shaped like:

```text
trace.<operation>.hits
trace.<operation>.errors
trace.<operation>.duration
```

`<operation>` describes the naming shape; the actual name is determined by instrumentation and naming mechanisms. Do not paste the literal placeholder into a query.

In Datadog tracer/Agent flows supporting corresponding stats generation, trace metrics are designed to reflect all instrumented traffic within that scope, rather than only counting traces kept for viewing. Mechanisms may compute or forward stats separately so that lowering compatible ingestion sampling does not automatically reduce request metrics by the same ratio.

### "All" must have a defined subject

Read this as instrumented traffic belonging to measured operation types, not every network packet, user, or business transaction outside that scope.

An uninstrumented operation does not automatically have trace metrics. Nor does a job bypassing the selected operation turn into an HTTP request just because the service name looks similar.

### Not every span automatically gets the same standard metric suite

Stats generation can relate to service-level spans or spans marked for measurement per tracer mechanisms. A custom internal span should not be assumed to automatically have the full standard hit/error/duration suite like an incoming request.

Check operations, span kinds, supported measurement flags or configs, and actual metric names. Do not enable measurement on every span just to get more metric names without evaluating cardinality and need.

## 4. Why does trace search show fewer items than request metrics?

Suppose in five minutes 10,000 requests are properly instrumented. The standard APM stats flow is confirmed to cover that set. Trace ingestion keeps a fraction for investigation and retention further selects a fraction for historical search.

You may see:

```text
Trace metric hits: 10,000 requests per window and count representation.
Ingested spans for observation: a fraction of generated spans.
Indexed spans for historical search: a fraction of ingested spans.
```

There is no contradiction merely because the three numbers differ.

Trace metrics answer quantitative questions about activity within the stats scope. Trace search lets you open data of operations or executions actually remaining available.

### Do not compare row counts with totals in a different unit

A search list may display spans or traces, with result limits or grouping. Meanwhile, one request has multiple spans.

Before reconciling, clarify:

- Which operation does one hit in the metric represent?
- What does one search row represent?
- Are time ranges and filters identical?
- Are you reading a per-second rate or a count over the window?
- Is the search set Live or indexed?

Do not take visible row count divided by hits and call it the exact sampling rate if the conditions above have not been verified.

## 5. Span-based metrics are generated from the ingested set

Span-based metrics are custom metrics configured from queries and attributes of spans that entered ingestion per product capabilities. They can answer questions beyond the standard trace metrics suite.

Example needs:

```text
Count ingested payment confirmation spans belonging to a finite result category.

Track the distribution of a numeric attribute on a selected operation.

Break down an internal operation by web, mobile, or partner channel.
```

Choose the right count or numeric distribution type per configuration capabilities. Do not force an ID into a measured quantity just because the field contains digits.

### The input set is not only indexed spans

In the span-based metrics model from ingested spans, data is generated from matching ingested spans, not only spans selected for indexing by retention filters.

Therefore, reducing retention after ingestion does not automatically shrink this metric if all input factors stay unchanged.

However, if reducing spans reaching ingestion, the input count generating the metric can drop. Do not assume the full stats mechanism of standard trace metrics automatically applies to every custom metric built from spans.

### One trace may have multiple matching spans

If a query selects all three payment attempts, the count measures three operations, not automatically one failed order or one errored incoming request.

The metric contract must explicitly state the unit: span, attempt, batch, or instrumented logical operation.

## 6. Comparison table of the three data sources

| Source | Dataset to understand | Typical impact of ingestion sampling | Impact of downstream index retention |
| --- | --- | --- | --- |
| Standard trace metrics in supported flow | Activity stats instrumented per APM scope | Can be preserved via compatible stats mechanisms; verify path in use | Does not automatically depend on raw indexed span counts |
| Span-based metric from ingested spans | Ingested spans matching query, fields, and rules | Can reduce input or change set composition | Does not automatically count only indexed portion |
| Search counts or aggregations on indexed spans | Retained spans still within retention and visible to user | Input already underwent prior decisions | Directly depends on indexed set and query |

This table is a reading guide, not a license to skip actual configuration. Different SDK, Agent, and collector paths can cause a metric to fall outside the first column's assumptions.

When reporting results, state the source type rather than just calling them "APM numbers."

## 7. Sampling in the OpenTelemetry SDK can happen too early

An OpenTelemetry SDK can decide not to record or export a portion of spans before the collector or Agent has a chance to generate stats from them.

Without another explicitly designed and supported stats branch covering that portion, the downstream receiver only knows the data it received.

```text
Real operations
→ SDK selects a portion
→ collector only receives selected portion
→ stats generated here cannot automatically see what never arrived.
```

Do not apply the statement "trace metrics are calculated on all traffic" unconditionally to every pipeline sending data to Datadog.

### Verify the specific pipeline

Record:

- SDK, sampler, and version.
- Where the Agent or collector receives data.
- Which component generates metrics or statistics.
- Whether sampling occurs before or after that component.
- Is a separate stats branch or adjustment mechanism supported?
- With which names and types is data represented in Datadog?

Do not use Datadog tracer sampling variables expecting a different SDK to change automatically. Nor assume a stats connector retains all information it never received.

## 8. Other limits also change coverage

Even within a flow with compatible stats, check errors outside sampling decisions:

- Tracer not loaded on some instances.
- Integrations not covering a route or operation.
- Agent or exporter failing to receive stats data.
- Queues, caps, or resources causing unexpected drops.
- Renamed service, env, or operation.
- Filters dropping a source group.
- Incorrect timestamps or units.

Do not use the fact that standard metrics do not depend on retention to infer they cannot suffer collection failures.

### Intentional sampling differs from overload loss

A sampler by design has an understood scope and mechanism. Overload drops can concentrate on bursts, large sources, or specific intervals, creating obscure biases.

If ingestion drops after queues fill up, you must not call it a successful sampling optimization without checking metrics coverage and investigative data.

## 9. A before-and-after rate change example

Assumptions for hand calculation:

- In the same window, 10,000 incoming requests are instrumented.
- Each request generates strictly one server span for the operation under test.
- Standard trace metrics flow is confirmed to cover all 10,000.
- Ingestion sampling is uniform per-request selection in the problem model.
- A custom span-based count counts only those server spans after ingestion.
- No other limits or data loss.

| Assumed ingest rate | Expected standard hits per confirmed scope | Expected span-based count input |
| --- | --- | --- |
| 20% | 10,000 | About 2,000 |
| 5% | 10,000 | About 500 |

If retaining raw spans for indexing decreases further, it can make the historical search set even smaller without automatically changing the two metrics branches generated earlier.

### Read type and window

10,000 is the count in the assumed window. On a rate chart, values are represented in appropriate time units, not necessarily showing this exact number at every point.

The quantities 2,000 and 500 are expectations under the sampling model, not guarantees that every trial yields exact figures.

The example does not assert every request always creates one span or every custom metric has the same usage billing unit.

## 10. Can you scale up inversely by rate?

In a simple statistical model, if every event in the set of interest is selected independently with known probability `p > 0`, you can use:

```text
Estimated event count = selected sample count / p.
```

For example, 500 samples with `p=0.05` gives an estimate of 10,000. This is an assumption-based estimate, not a complete ledger.

### When not to apply mechanically

- Multiple rules with different probabilities exist.
- Caps change effective rates under load.
- Sampling prioritizes errors or latency.
- Supplementary single-span sampling exists.
- One request generates varying span counts.
- Non-random data loss occurs due to queues or network.
- Queries only view indexed sets or top groups.

Do not assume a custom span-based metric automatically scales up by a rate you remember from config. If a product has a specific adjustment or weighting mechanism, that contract must be verified.

### Target rate differs from known effective probability

A rule set to 20% does not prove every span in a mixed set has probability 0.2. Remote decisions, matching conditions, limits, and multiple sources can alter the model.

Measure and understand decision points before using a number as a multiplier.

## 11. When can error rates stay nearly preserved in a sample?

If sampling selects uniformly, independently of errors, and with enough observations, the error rate in the sample can be a useful estimate of the true rate under those assumptions.

That does not mean the ratio stays exact over every small interval.

Suppose there are 1,000 requests, of which 10 error. With an independent `p=0.05` model, expect about 50 requests and 0.5 errored requests in the sample.

Probability of selecting zero errors out of 10 errors:

```text
(1 - 0.05)^10 ≈ 0.599.
```

About 59.9% under the illustrative model. A sample set with 0 errors does not automatically prove the service has no errors.

### Error-prioritized selection drastically shifts rates

If keeping all errors yet only a fraction of successes, that set is valuable for finding errors yet biased for computing all-request error rates.

Do not take extra individual error spans divided by other representative server spans to produce a rate where the two parts lack the same contract.

Rates require numerator and denominator to share the same unit of work, time scope, and coverage.

## 12. Duration is not multiplied like counts

A span measuring 200 ms in the sample is still an operation measuring 200 ms. With `p=0.1`, multiplying duration to 2,000 ms does not recover the operation's "true time."

Sampling reduces observation count; it does not make individual requests run proportionally faster.

Questions to separate:

```text
Latency of a specific operation.
Average latency of the observed set.
Total duration of operations within a scope.
Percentiles of the all-request distribution.
```

With a representative sample, averages or percentiles can be estimated, subject to uncertainty and appropriate data requirements. With a sample containing only slow requests, they describe the kept slow set, not automatically the entire service.

### Do not average group percentiles

The average of P95s across individual services, instances, or buckets is not automatically the P95 of the combined request set. Distribution data and supported aggregation functions are needed.

A span-based distribution from a numeric attribute helps analyze the distribution of matching ingested spans. It does not automatically recover observations before ingestion that never arrived.

## 13. Select hits/errors/duration on the right span type

A checkout request may generate:

```text
One checkout HTTP server span.
Two HTTP client attempts to payment.
One payment HTTP server span per processed attempt.
Multiple internal database spans.
```

If a span-based metric query selects every span with `service:checkout-api`, counts can include internal and client operations per naming models, not just incoming server requests.

Explicitly specify:

- Operation or span kind to select.
- Logical resource if needed.
- Service and environment.
- Outcome classification field.
- Whether one span represents an attempt, request, or batch.

### Child span errors differ from parent request errors

A failed first attempt followed by a successful later attempt can create an error on one span while the parent request still succeeds. Both numbers have value if named accurately.

Do not name a metric `failed_orders` if it actually counts errored HTTP attempts without verifying the logical outcome of the order.

## 14. Per-service retention can change set composition

Suppose requests pass through A→B→C. A trace-level decision can be propagated from the entry point per supported mechanisms, while some spans at C are kept individually when trace-level did not select.

A span-based metric on C may receive:

```text
Spans from the trace-level kept portion.
Plus supplementary spans matching the single-span rule.
```

This is no longer a set you can scale up solely by the trace-level rate while ignoring the supplementary portion.

Similarly, a per-process cap and changing replica counts can alter ingested volume per service even when total requests stay nearly constant.

Identify which sources and decisions truly contribute to the metric before comparing across services or versions.

## 15. Retention changes yet generated metrics can remain

A span can age out of the Live window or not be indexed long-term, while metrics generated from it still belong to their corresponding metrics lifecycle.

Hence it is possible to:

```text
Have metric points for past timestamps.
No longer be able to open individual contributing spans.
```

That is not automatically a correlation bug. Aggregated data does not contain enough payload to reconstruct every individual request.

### New metric definitions do not generate history automatically

When configuring a new span-based metric, verify start times and historical capabilities supported by the product. Do not assume previously indexed old spans will be re-scanned to generate metric data retroactively.

Editing a metric query today also does not automatically reinterpret all historical points under the new contract.

Record timestamps to distinguish data before and after changes.

## 16. Design span-based metrics with a clear contract

An example requirement:

```text
Count ingested payment confirmation attempts,
select exact operation payment.confirm,
group by env, service, and finite result.category.
```

The name can clearly reflect that this is an observed operation set, such as an internal namespace for span-generated metrics. Do not choose a name promising every transaction if the source lacks that guarantee.

For numeric metrics:

```text
Attribute: duration_ms or a verified numeric quantity.
Unit: ms.
Span set: same operation and boundary.
Result type: distribution or supported aggregation.
```

Do not use request IDs, user IDs, or full URLs as default dimensions. Those fields can help in traces yet create huge combinations when used to generate metrics.

### Resource normalization helps query scope too

`GET /orders/{order_id}` helps select work types. If each ID becomes a new resource, metrics or groupings can fragment and expected name filters will fail to match.

Normalize at the right supported mechanism and check final records/spans, not just names constructed in code.

## 17. Workflow to verify which metrics sampling affects

### Step 1: identify the real path

Record tracer/SDK, Agent/collector, where stats are generated, and sampling decisions. Map post-ingestion retention separately.

### Step 2: choose a lab workload with known units

For example, a route creating one server span and a fixed number of child spans per a verified model. Record true request counts from an appropriate source, rather than using the selected trace set itself as the sole source of truth.

### Step 3: record baseline

Check standard trace metrics, span-based metrics, and ingestion figures across the same env/time/operation. Confirm pipeline errors are not rising.

### Step 4: change one factor

Modify only one ingestion sampling policy within assigned scope. Confirm configuration took effect and affected instances received it.

### Step 5: reconcile against expectations

If the trace metrics flow is confirmed to have compatible full stats, it should continue reflecting workload per contract. Span-based counts can change with the ingested portion.

If both drop, check workload, sampling position, and stats branches before claiming the product is broken. If the custom metric does not drop, check whether supplementary sources, non-matching rules, or another wrong assumption exist.

### Step 6: test retention separately

Change retention in a separate test if within scope. Divergent expectations between indexed search sets and metrics created before retention must be documented explicitly.

Do not simultaneously change sampling, instrumentation, and resource naming if doing so leaves you unable to tell which factor caused the difference.

## 18. Variables to hold constant when comparing before and after

| Group | Must verify |
| --- | --- |
| Workload | Comparable request/job types and representative volume |
| Source | Instance count, versions, entry points |
| Instrumentation | Operations and spans per unit of work |
| Sampling | Rules, remote decisions, caps, single-span policies if any |
| Pipeline | Export, Agent, queue, and forwarding errors |
| Metrics | Type, unit, query, grouping, and rollup |
| Search | Live vs. indexed, time range, permissions, and limits |
| Timing | Timestamps, full vs. still-open buckets, late-arriving data |

A count drop in an incomplete final bucket is insufficient to prove sampling impact. Nor can a rate from a different window be compared directly with unconverted total requests.

Record assumptions and unmeasured portions. Do not demand every result fit a formula strictly when time boundaries or sample selections are not yet equivalent.

## 19. Metric discrepancy triage table

| Symptom | Direction to check |
| --- | --- |
| Standard hits higher than trace search | Stats scope vs. retained span set, search limits, and units |
| Span-based count drops after ingestion rate lowers | Metric input from ingested spans, workload count, and other rules |
| Span-based metric unchanged when index retention drops | Metric created before index decision; verify real path |
| Trace metrics drop after SDK head sampling | Sampling before stats generation point, SDK/collector source, and separate stats branches |
| Error rate from search higher than service metric | Retained set prioritizes errors or different span types |
| Very large duration after scaling by rate | Confusing count correction with duration values |
| Metric count grows rapidly | Dynamic tags, unnormalized resources, or newly generated metrics |
| Old metrics exist yet spans cannot be opened | Aggregate lifecycle differs from raw/indexed data |
| Usage drops alongside rising queue drops | Unexpected data loss, not just intentional optimization |

Each row is an inspection direction. Pipeline- and version-specific evidence is needed before confirming root cause.

## 20. Costs and data governance

Standard trace metrics and custom span-based metrics have separate data mechanisms and usage accounting per product. Do not treat every metric originating from APM as the same billable resource type.

Factors to evaluate:

```text
Ingested trace or span volume.
Indexed portion.
Newly created metrics and metric types.
Tag combination or dimension cardinality.
Percentiles or enabled numeric configurations.
Related tracer, Agent, and pipeline resources.
```

Do not bring pricing or billing formulas from another organization into decisions. Use your organization's actual usage data and current terms.

Sensitive span attributes still require protection even if used only to generate metrics. Do not send tokens or personal data just to get a stats grouping. Numeric output metrics do not mean source data was never processed.

## 21. Statistical source contract template

```text
Operational question:
Metric / type / unit:

Type: standard trace metric / span-based metric / search aggregation
SDK/tracer and version:
Agent or collector:
Metric generation point:
One hit or observation represents:
Operation / service / env / resource:

Sampling before generation point:
Full stats branch if any and evidence:
Single-span sampling or other limits:
Retention after generation point:
Remaining coverage gaps:

Query, grouping, and rollup:
Verification workload and UTC timestamps:
Before and after results:
Statistical or estimation limits:
Tags and usage:
Change timestamp and owner:
```

This template is a verification note, not a Datadog configuration schema. Do not enter credentials or unnecessary real payloads.

## 22. Thought exercise

A service receives 10,000 requests, each with one server span and multiple child spans. Standard trace metrics in the flow are confirmed to cover server requests. Ingestion sampling drops from 20% to 5%. A custom metric counting ingested server spans drops, while an operator computes error rate from an error-prioritized indexed set and uses that value as the service-wide rate.

Answer the following:

1. How do standard hits and custom metric inputs differ in expectation?
2. Why not count all child spans as incoming requests?
3. Does lowering index retention automatically deprive the ingest-based span metrics branch of input?
4. How can the error rate computed from an error-prioritized set be skewed?
5. If an OpenTelemetry SDK samples before the collector generates stats, which assumption must be re-verified?
6. When is `count / p` merely an estimate, and when does it lack sufficient basis to apply?
7. Why not multiply individual span durations by `1/p`?
8. Which factors must be held equivalent in a before-and-after test?

A satisfactory response accurately identifies metric generation points, observation units, and selected sets, rather than applying one blanket explanation "sampling does not affect metrics" to every pipeline.

## 23. Self-check

1. How do standard trace metrics differ from span-based metrics in input set and stats mechanics?
2. Why must "all traffic" be tied to instrumentation scope and operations?
3. What can sampling occurring before the metric generation point do that downstream retention cannot?
4. Which conditions can invalidate the full-stats assumption for an SDK or collector?
5. Why do trace search and service metrics not necessarily have the same counts?
6. What uncertainty does a uniform sampling rate still carry for rare errors?
7. How can single-span sampling and rate limits break a single global correction factor?
8. How can generated metrics remain while original spans are no longer searchable?
9. What evidence confirms both controlled ingestion and meaningful operational metrics?

Answer using data paths, metric generation timing, and work units. When those three parts are clear, you can use trace metrics to quantify, span-based metrics to answer custom questions, and traces to investigate without mixing different datasets.