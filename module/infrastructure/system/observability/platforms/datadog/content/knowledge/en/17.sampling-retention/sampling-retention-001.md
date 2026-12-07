# Distinguishing Collection, Ingestion Sampling, and Retention Filtering

A request having executed does not mean you will always be able to find its detailed trace. The request might not have been instrumented, the span might not have reached Datadog, or the data was ingested but not selected to be retained for later search.

The three concepts to separate are:

- **Collection:** generating and forwarding telemetry from application activity through the configured collection pipeline.
- **Ingestion sampling:** deciding which portion of traces or spans is sent into Datadog APM.
- **Retention filtering:** selecting ingested data to index and retain for corresponding search and analysis goals.

This lesson belongs to the **Sampling and Retention** chapter. The goal is to read each layer accurately, choose the right place to adjust, and avoid wrong conclusions when a trace cannot be found. The counts, rates, and services in this lesson are illustrative examples, not Datadog default configurations.

## 1. Start from four different questions

| Question | Evidence to look for |
|---|---|
| Did the application process that request? | Business evidence, logs, or source measurements |
| Was the operation instrumented into a span? | SDK, integration, custom instrumentation, and context |
| Was the span ingested? | Sending status, ingestion configuration, recent data, and usage |
| Was the span indexed and still available when searching? | Retention filter, search source, time range, and read permissions |

If you only answer the last question with an empty result, you do not yet know which layer caused the missing data.

Example:

> No trace found for checkout at 10:00.

You may need to check sequentially:

```text
Did checkout occur?
    → Does the SDK measure this operation?
    → Was context propagated properly?
    → Did data reach the Agent and Datadog?
    → Did ingestion sampling select it?
    → Did retention keep it?
    → Are you searching the right source and time range?
```

Changing retention does not fix an SDK that has not been loaded into the process.

## 2. Use the pipeline model without mistaking it for a sequential checklist

Learning model:

```mermaid
flowchart LR
    A["Application activity"] --> B["Instrumentation and collection path"]
    B --> C["Ingestion decision"]
    C --> D["Ingested spans"]
    D --> E["Search near ingestion time"]
    D --> F["Retention filtering"]
    F --> G["Indexed spans or traces"]
    G --> H["Historical search on available data"]
```

Datadog distinguishes the ingestion mechanism in the SDK/Agent from retaining data after ingestion. Both layers can be managed, but they serve different decisions. [The Trace Pipeline documentation](https://docs.datadoghq.com/tracing/trace_pipeline/)

The diagram above is a classification model. A sampling decision can be made in the SDK right at the start of a trace, rather than necessarily waiting for every span to finish before passing through a physical "sampling box."

What to keep in mind is the data dependency relationship:

```text
No span created or forwarded properly
    → downstream layers do not automatically have that span to select.

Span not ingested
    → a retention filter cannot select it from data that is not present.
```

### Collection is a broad scope of work

In this lesson, "collection" includes integrating the SDK into the application, creating spans for the operations that need observability, and configuring an appropriate delivery path.

It does not mean a single switch guarantees recording every action across the entire system.

An application with HTTP instrumentation may still lack operations for an unsupported database driver or a worker that has not loaded the SDK.

## 3. Collection layer: what is there to observe?

Instrumentation creates spans for selected frameworks, libraries, or custom logic. Automatic SDKs can provide spans for supported integrations; custom logic may require custom spans. [Application Instrumentation documentation](https://docs.datadoghq.com/tracing/trace_collection/)

Items to confirm before discussing sampling rates:

| Item | Question |
|---|---|
| Process | Does the exact process serving the request have the SDK? |
| Runtime | Are the runtime and SDK versions compatible? |
| Integration | Is the framework, client, or driver to be measured supported and enabled? |
| Context | Do related steps share the trace relationship as designed? |
| Lifecycle | Are spans finished and flushed according to the SDK mechanism? |
| Transport | Can the application send data to the configured destination? |
| Identity | Are service, env, and version correct? |

### You cannot sample an uninstrumented operation

Suppose a checkout request has:

```text
HTTP entry
    → validate cart
    → calculate tax in custom code
    → call payment
```

If the tax calculation code does not have its own span, increasing ingestion to 100% does not automatically break that step down into a tax calculation span. You only get more data for the operations that are already instrumented.

Nor can you use a retention query on an attribute not yet recorded on the span to retain the desired business group.

### Broken context makes "complete data" still hard to investigate

Producer and consumer may both send spans, yet context across a queue is lost. In that case, they may appear in separate traces.

Trace context propagates identity and sampling information across components in formats supported by the SDK. [Trace Context Propagation documentation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/)

A query for "checkout traces with a downstream consumer" may return empty even though the consumer is active. You need to check relationships, not just total span counts.

## 4. Ingestion sampling layer: selecting data entering Datadog APM

Ingestion sampling affects what data is sent into Datadog. Mechanisms can reside in the SDK and the Agent. Head-based sampling decides at the start of the trace and propagates the decision via context; additionally, there are mechanisms to keep error, rare, or single spans with specific scopes. [Ingestion Mechanisms documentation](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/)

Two goals typically need balancing:

```text
Having enough samples for investigation
and
controlling ingested data volume along with collection pipeline resources
```

Do not evaluate goals with a single global percentage. A high-traffic source and a rare endpoint have different observability needs.

### Sampling is not a transport error

Distinguish between:

| Case | Meaning |
|---|---|
| Data not selected by policy | Intentional selection by the sampling mechanism |
| SDK not loaded | Desired data was never generated |
| Unable to connect to Agent | Delivery path error |
| Agent overloaded or reporting errors | Need to investigate collection/forwarding capacity |
| Wrong service or env when searching | Data may fall outside the query scope |

A proper sampling policy does not need to be "fixed" like a network error. Conversely, a network error must not be treated as a valid sampling method to save data.

### A rate only has meaning within its selected scope

"Keep 20%" needs to answer:

```text
20% of traces starting where?
By which service, resource, or condition?
Are other mechanisms supplementing data?
Are there rate limits or other constraints?
Which SDK/Agent version is in effect?
```

Do not multiply an assumed rate across all traffic when different groups actually have different policies.

## 5. Keeping a trace and keeping certain spans are two different goals

A distributed trace can contain many spans across multiple services. Sometimes you need full context of a request; other times you only need one specific operation.

Example:

```text
checkout-api
├── inventory
└── payment
    └── gateway call
```

If only the payment span is additionally kept, you can partially investigate that operation. You do not yet have grounds to claim all spans of checkout were fully ingested.

Error/rare and single-span mechanisms in the product have their own conditions. Do not treat them as a guarantee of keeping every errored distributed trace under all configurations. [Ingestion Mechanisms documentation](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/)

### "Keep all errors" must be defined precisely

There are at least three questions:

1. Are spans created for every errored operation that needs to be measured?
2. Is sufficient error data ingested under which mechanism and limits?
3. Is error data retained for later search under which retention policy?

A `status:error` retention filter only handles the third layer. It does not recover spans that were never ingested.

Also distinguish:

```text
Keeping error spans
```

from:

```text
Keeping the entire trace containing an error span
```

The two options have different data volumes and investigative capabilities.

### Do not strip context while trying to optimize one operation

If the goal is to understand why checkout is slow across multiple dependencies, keeping only a payment span may be insufficient. You need to consider trace completeness, especially for questions based on multi-span relationships.

Choose the policy based on the investigation question, then verify the actual structure of the remaining data.

## 6. Retention filtering layer: selecting ingested data to index

Retention filtering operates on ingested data. The query selects the group, and the rate determines the portion indexed. Configuration can distinguish between retaining matching spans and also retaining the full trace; the order of custom filters also affects the outcome. [Trace Retention documentation](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/)

Retention in this context is not just a "number of days" field:

| Concept | Question |
|---|---|
| Retention query | Which group of spans belongs to the policy? |
| Rate | Which portion of the matching group is selected? |
| Retention scope | Matching spans or the entire trace per configuration capabilities? |
| Availability duration | How long is the data kept searchable? |
| Order/overlap | Which rule decides when multiple queries match? |

Do not say "100% retention" without specifying scope. In this lesson, saying a 100% rate means selecting the entire eligible group at the specified retention layer, not all application activity.

### Retention does not reduce previously ingested data

If the goal is to reduce ingestion volume, lowering only the retention rate does not directly turn bytes already sent to APM into uningested data.

Conversely, lowering ingestion reduces the input data that any retention filter can select from. That is a change in observability, not just tweaking a cost parameter.

### Policy changes are not historical recovery

Creating a new retention filter is not a replay request to recover spans that were unselected or uningested in the past.

When you need a historical trace, check the actual data source still available. Do not promise recovery by configuring a new rate.

## 7. Searching near ingestion time differs from searching indexed data

Trace Explorer distinguishes Live Search on recently ingested data from searching indexed data. According to current documentation, Live Search has a 15-minute rolling window; retention duration for indexed data depends on the relevant retention mechanism. [Trace Explorer documentation](https://docs.datadoghq.com/tracing/trace_explorer/)

Example:

```text
10:00: A span arrives at Datadog.
10:02: Searchable within the appropriate Live scope.
Later: Historical search requires data retained under the corresponding policy.
```

If you see a span in Live and then cannot find it in history, this may be a data source difference. That alone is not enough to call it an SDK bug.

### Check search state before comparing counts

Explicitly note:

```text
Live or indexed?
Which absolute time range?
What is the span query?
Which service, env, and version?
Looking at spans or traces?
Are there read permissions and scope restrictions?
```

Two screenshots with the same query but different search modes are not equivalent measurements.

### One trace appearing does not prove the whole group was kept

One found sample is evidence for that sample. To claim that errored checkout traces are always kept by design, you need to inspect configuration, data sources, and perform proper verification.

Especially for rare events, not seeing a trace in a small test run might simply mean no sample occurred, which is insufficient to accurately evaluate the rate.

## 8. Volume example across layers

Assume a simple model:

- There are 10,000 requests of the same type.
- Instrumentation creates 5 spans per request.
- The collection path works as assumed.
- Ingestion selects strictly 20% of traces.
- Each trace in the sample still has 5 spans.
- A single retention policy selects strictly 10% of ingested traces.
- There are no supplementary mechanisms or overlapping filters.

This is a mathematical model to distinguish layers, not a description of default configurations.

| Layer | Traces in model | Spans in model |
|---|---:|---:|
| Instrumented activity | 10,000 | 50,000 |
| Ingested after 20% sampling | About 2,000 | About 10,000 |
| Indexed after selecting 10% of ingested | About 200 | About 1,000 |

Overall rate in the model:

```text
20% × 10% = 2%
```

About 2% of initial traces are selected for the indexed set under the assumptions above.

### What the model does not allow you to conclude

From this, you cannot infer that:

- A real system's indexed count is always exactly 200.
- Every real trace has the same number of spans.
- Every sampling mechanism behaves like two independent selections on traces.
- Cost decreases by the exact same ratio.
- 98% of requests have no APM metrics.
- A retention rate can always be multiplied directly with any observed rate.

If in practice extra error spans are kept or span-level retention is used, the relationship between trace count and span count already differs from the model.

### Two different changes

Keep ingestion at 20%, increase the model's retention to 50%:

```text
Ingest remains about 2,000 traces.
Indexed increases from about 200 to about 1,000 traces.
```

Keep retention at 10%, increase ingestion to 50%:

```text
Ingest increases to about 5,000 traces.
Indexed is about 500 traces.
```

The two changes increase the historically searchable portion in different ways and affect different data layers.

## 9. Prioritized datasets can distort intuition

Suppose there are 1,000 requests:

```text
990 successes
10 errors
```

Error rate of the original set:

```text
10 / 1,000 = 1%
```

Suppose a set selected for investigation keeps:

```text
99 successes
10 errors
```

Rate in that set:

```text
10 / 109 ≈ 9.17%
```

An error-prioritized set can be very useful for reading evidence. However, an error rate calculated directly from the Count of that set does not represent the same population as the original set.

### A good sample for investigation is not necessarily good for SLIs

| Goal | Requirement |
|---|---|
| Inspecting rare errors | Having evidence from the error group |
| Comparing request types | Having sufficient service/resource scope and attributes |
| Measuring error rate across all traffic | Numerator and denominator representing the same target set |
| Analyzing a complex trace | Having appropriate span context |
| Tracking cost | Usage metrics at the right layer and right unit |

Do not call a query already filtered by `status:error` the service-wide error rate just because every result row is an error.

### Do not automatically scale up every result

If a 10% rate is known, multiplying Count by 10 can only be an estimate when sampling assumptions hold.

That approach does not automatically:

- Recover individual dropped traces.
- Correct for prioritization bias by error or latency.
- Recreate missing relationships between spans.
- Turn unique counts into exact numbers.
- Restore percentiles of the entire dataset.
- Compensate for uninstrumented operations.

Before adjusting numbers, determine what you are trying to measure and how the available set was produced.

## 10. Distinguishing APM trace metrics and custom metrics from spans

Standard APM trace metrics measure requests, errors, and latency for supported operations. With the documented Datadog path, they are not reduced by trace ingestion sampling. However, if an OpenTelemetry SDK already sampled beforehand, metrics may only be calculated from the remaining sample; the position of sampling in the Collector also matters. [Trace Metrics documentation](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/)

"Unaffected by ingestion sampling" does not mean an uninstalled SDK or missing integration still produces metrics. A valid collection path and an understanding of which operations generate metrics are required.

Custom metrics from spans are a different source: they use ingested spans, regardless of whether those spans are indexed by a retention filter. Spans dropped before ingestion are not present to generate this type of metric. [Generate Custom Metrics from Spans and Traces documentation](https://docs.datadoghq.com/tracing/trace_pipeline/generate_metrics/)

| Source | Input set to understand |
|---|---|
| Standard APM trace metrics | Statistics mechanism of the instrumentation path in use |
| Custom span-based metric | Ingested spans matching the query |
| Count in indexed search | Spans present in the indexed set and query scope |
| Count in Live Search | Ingested spans within the selected window |

### Why do two numbers differ?

Suppose 10,000 requests are properly instrumented via the standard statistics path, while a detailed query only shows a sample of 500 entry spans.

You may have:

```text
APM hits: reflects activity according to the metrics mechanism
Indexed entry span count: 500 in the search set
```

Do not expect them to be equal before verifying sources and units.

Similarly, a metric named "requests" generated by an application team from ingested spans does not automatically become a standard APM metric just because the name looks similar.

## 11. Choose the adjustment layer by problem

| Problem or need | Layer to check first |
|---|---|
| No spans for a running framework | Instrumentation and SDK |
| Only service A visible, downstream service B missing | B's instrumentation, propagation, delivery path, and ingestion |
| Trace delivery connection errors | Transport, Agent, and configuration |
| Ingested data volume too high | Ingestion configuration and volume-generating sources |
| Span present in Live but not searchable later | Retention and search source |
| Need to keep multi-span context | Trace-level retention and input completeness |
| Service metrics exist but raw traces are few | Compare metrics mechanism with the trace set |
| A business group cannot be found | Is the attribute recorded and present in the appropriate data? |

Ingestion Control helps view per-service configuration, volume, and mechanisms contributing to ingestion. Use it to inspect what is currently applied before choosing a new rate. [Ingestion Controls documentation](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_controls/)

### Do not change all three layers at once

If SDK, ingestion, and retention are all changed in one go, the subsequent results are very difficult to attribute to a cause.

A verifiable cycle:

```text
Baseline
    → change one clear target
    → generate identifiable lab traffic
    → inspect the right data layer
    → record results and limits
```

When investigating a collection issue, keep known sampling policies stable if possible so no new variables are introduced.

## 12. Track usage in the right units

Relevant usage metrics include:

```text
datadog.estimated_usage.apm.ingested_bytes
datadog.estimated_usage.apm.ingested_spans
datadog.estimated_usage.apm.indexed_spans
```

Ingest metrics by bytes and indexed metrics by spans serve two different measurement dimensions. Ingestion reason helps find the mechanism contributing data. [APM Usage Metrics documentation](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/)

Start with meaningful groupings:

```text
Environment
Service or sampling service
Ingestion reason
Time range
```

### A span does not have a fixed size

Two groups both having 1,000 spans, where one group contains larger metadata or stack traces, can generate different byte volumes.

Therefore:

```text
Reducing span count by 50%
```

does not automatically equal:

```text
Reducing ingested bytes or the bill by exactly 50%
```

Actual measurements and contract-based billing mechanics are needed. This lesson does not provide pricing or treat sampling as a linear cost predictor.

### Indexed volume is not just trace count

A trace with 5 spans and a trace with 500 spans have different impacts when retaining the entire trace.

If adding trace-level retention for a group with large fan-out, you must look at indexed spans rather than only the count of selected traces. A low rate on large traces can still result in many retained spans.

## 13. Verify with a targeted lab session

You do not need large traffic volumes to understand the layers. You need an identifiable workload and clear verification questions.

### Preparation

```text
Service: sampling-lab
Environment: lab
Version: a value for the test session
Operation: a known synchronous path
A lab.run attribute for identification
Absolute time range
SDK and Agent versions
Current sampling mechanisms
Relevant retention filters
```

Do not put a different ID for each request into the service name. Use appropriate lab attributes to locate samples and manage test data.

### Verify collection

1. Confirm the SDK is loaded in the right process.
2. Execute the code path with the chosen integration or custom span.
3. Check SDK/Agent errors and context.
4. Confirm `service`/`env`/`version` metadata.
5. Check spans of representative operations.

A successful request log does not replace evidence that the tracer created and sent spans.

### Verify ingestion

Record effective configuration and ingestion reasons that have data. Use a window near the test time to inspect the ingestion source.

Do not demand that a batch of ten requests at a 10% rate always yields exactly one trace. With small samples and supplementary mechanisms, that expectation is unreliable.

If you need to reconcile rates, use an appropriate measurement window and data volume while keeping assumptions clear. Do not turn increasing test volume into an unintended production action outside the lab goal.

### Verify retention

Choose a query narrow enough to know which span types match. Inspect the filter, rate, and retention scope. Search again in indexed data within the appropriate time window, recording the observed retention mechanism.

Do not use a trace appearing right after a change as proof that data will remain available at all future times.

## 14. Interpreting the result when a trace is not found

A decision tree:

```text
Is there evidence the request ran?
  Unclear → check business source

Was a span created for that path?
  Unclear → check SDK and integration

Are there delivery or receiver path errors?
  Yes → address transport/receiver layer

Did ingestion select the appropriate data?
  Unclear → inspect configuration and mechanisms

Searching Live or indexed?
  Indexed → check retention and time range

Did context split operations into another trace?
  Possible → check propagation

Are the query and permissions right?
  Unclear → verify scope before concluding
```

When evidence is insufficient, state:

> Trace not found yet in the inspected source, query, and window.

Do not say:

> The request did not happen.

### Short report template

```text
Question:
Why was the lab session trace not found?

Source evidence:
Confirmed work count and timestamps

Collection:
SDK, integration, delivery errors, and context relationships

Ingestion:
Effective configuration, data sources, and usage

Retention:
Related filters and scope of indexed data

Search operation:
Query, Live/indexed, time range, permissions

Conclusion:
Confirmed layers and remaining inconclusive parts
```

Being able to report limits accurately is part of sampling expertise, not just knowing how to set a rate.

## 15. Misconceptions to fix with specific questions

| Misconception | Replacement question |
|---|---|
| The Agent is running so every request has a trace | Which process's SDK and integration are creating spans? |
| Retention is 100% so every request is searchable | 100% of which set of ingested spans? |
| 10% ingestion means all APM metrics drop to 10% | Are you reading raw spans, trace metrics, or custom metrics? |
| Keeping errors keeps full error traces | Does the mechanism keep spans or whole traces, and with what limits? |
| Missing from history is an SDK bug | How do Live and indexed differ in this search? |
| Indexed count is total system traffic | How was that set selected and sampled? |
| Increasing the rate recovers old data | Is there any actual source still holding the data? |
| Adding more retention filters always adds cumulatively | How do overlapping filters and evaluation order decide? |
| One trace with all services proves full coverage | Have other code paths and samples been checked? |
| Sampling is purely a cost problem | What are the investigation questions and rare data that must be kept? |

A good design starts with observability goals:

```text
Need to know overall error rate?
Need to read rare cases?
Need to query multi-span relationships?
Need to keep context for a long workflow?
Which data volume needs controlling?
```

Only then choose the corresponding mechanisms and rates.

## 16. Exercises and self-check questions

### A — Retention does not fix collection

A worker does not have the SDK installed, yet a retention filter selects 100% of the worker's service. Will new spans appear?

Not from that filter. Instrumentation and a collection pipeline are required before the retention layer has data to evaluate.

### B — 100% of what?

There are 1,000 instrumented traces in the simple model. Ingestion selects strictly 20%, and retention selects all ingested traces. What is the expected indexed count?

About 200 under the assumptions. 100% retention does not change the input sample to 1,000.

### C — Same counts, different sources

APM metrics report 10,000 hits while an indexed query sees 300 entry spans. Is that enough to conclude the metrics are wrong?

Not yet. You must confirm the metrics mechanism, indexed set, sampling, operation, and time window. Two sources do not necessarily share the same input.

### D — Counting errors from a prioritized set

The original set has 990 successes and 10 errors. The kept set has 99 successes and 10 errors. Which rate applies to all traffic?

The original set rate is 1%. The 9.17% rate belongs to the kept set under the assumptions, and is not automatically the all-traffic SLI.

### E — Large traces

Two groups have the same number of retained traces. Group A has 5 spans/trace, Group B has 100 spans/trace. Are indexed spans the same?

No when keeping entire traces under the assumptions. You must inspect span counts and appropriate data sizes, not just trace counts.

### F — OpenTelemetry sampling

An OpenTelemetry SDK dropped data before reaching a downstream metrics generation step. Can you assume those metrics still reflect full traffic?

No. Determine where metrics are generated and where sampling occurs in the collection pipeline in use.

### Self-check

1. Which three decisions do collection, ingestion, and retention answer?
2. Why does the three-layer diagram not mean sampling always occurs after spans finish?
3. Can an uninstrumented operation be added by increasing a rate?
4. Why is proper context important for both trace shape and sampling?
5. How does keeping a span differ from keeping an entire trace?
6. Can a retention query process uningested spans?
7. In which data source does Live Search differ from indexed search?
8. When is multiplying two rates only a simplified model?
9. Where do standard trace metrics differ from custom metrics from spans?
10. When a trace cannot be found, at which layers must evidence be recorded?

You have mastered this topic when you can identify which layer is limiting the data, choose the right place to adjust, and interpret what a search result can or cannot prove.