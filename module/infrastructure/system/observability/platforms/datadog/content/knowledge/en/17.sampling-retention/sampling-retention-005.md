# Distinguishing Whole-Trace Sampling from Keeping Individual Spans

A checkout trace can contain dozens of spans: receiving the HTTP request, validating the order, calling payment, and querying data. If sampling at the trace level, the decision aims to keep an execution along with related context. If keeping only one critical span, you may still have evidence of that operation, yet do not automatically have the entire chain that led to it.

In Datadog APM, you must distinguish **trace-level sampling**, **single-span sampling in supported collection paths**, and **selecting spans to index after ingestion**. All three can be described with the word "keep," yet they occur at different hops and answer different needs.

This lesson explains the selection unit, impact on context, and which inferences remain valid. Mechanisms, configuration names, and trace-context retention capabilities must be verified per specific tracer, Agent, and product; do not treat all SDKs as having the same implementation.

## 1. Learning objectives

After this lesson, you can:

- Distinguish a trace, a span, and the unit a policy is selecting.
- Explain the goal of sampling decisions propagated via trace context.
- Describe when single-span sampling supplements evidence for traces not kept at the trace level.
- Distinguish sending individual spans to ingestion from selecting ingested spans to index.
- Recognize missing context and avoid piecing together an unsupported story.
- Evaluate bias when using intentionally kept sets to compute rates or percentiles.
- Design small tests verifying policy, data, and usage.

You should know that instrumentation generates spans, while the collection pipeline and retention affect data that can be searched later.

## 2. Trace and span are two different levels

A trace represents a single execution in tracing relationships. A span is an operation with time boundaries, identity, and context within that trace.

Example:

```text
Trace T
└─ checkout-api: POST /orders
   ├─ validate-order
   │  └─ database: read cart
   ├─ payment-api: POST /charges
   │  └─ database: record payment result
   └─ database: save order
```

Each span has its own ID. Spans belonging to the same trace share a trace ID per the context model. Parent-child relationships help understand work structure.

### One span can be useful yet lack the full story

An errored `POST /charges` span shows how the payment operation was observed. It does not by itself tell whether checkout retried, fell back, or returned an error to the user if those spans and data are missing.

The trace ID identifies relationships when data is present. It does not contain a copy of every other span's content for recovery from a single span alone.

### A trace is not always a monolithic payload

A distributed system can export data across multiple processes, timestamps, or trace chunks per tracer mechanisms. A trace-level decision is a logical scope; it does not guarantee every byte of the trace is sent in a single packet.

This matters when network errors, queues, limits, or unfinished spans occur.

## 3. Three questions to ask when seeing the word "keep"

```text
Keep which unit: trace or span?

Keep at which stage: before ingestion or after ingestion?

Keep for what purpose: export data, view near-real-time, or historical search?
```

| Mechanism | Selection unit or focus | Conceptual position | Goal |
| --- | --- | --- | --- |
| Trace-level sampling | Trace or trace decision per supported model | Tracer/Agent in the collection pipeline | Select executions with related context to send |
| Single-span sampling | Span matching conditions per supported tracer | Collection pipeline before or during corresponding intake | Keep evidence of critical operations when trace-level sampling does not keep the trace |
| Span-based retention | Ingested spans matching index policy | After ingestion | Make selected data historically searchable within retention period |

This table describes roles, not an exact diagram of every version. In particular, do not apply Datadog tracer config variables to an OpenTelemetry SDK just because both create spans.

## 4. Trace-level sampling prioritizes an execution's context

A trace-level sampling model can decide for a trace at an appropriate point and then propagate state to compatible hops.

```mermaid
flowchart LR
    A[Entry point creates context] --> B[Trace-level sampling decision]
    B --> C[Propagate context across services]
    C --> D[Related spans exported per mechanism and policy]
    D --> E[Datadog ingestion]
```

The value of this approach is seeing relationships: incoming requests, dependencies, retries, and instrumented steps can be read in one structure.

### Does not mean every span is guaranteed complete

Even when a trace selection decision is properly propagated, data can still be missing due to:

- Uninstrumented operations.
- Context lost across async boundaries, proxies, or messaging.
- Another tracing system handling decisions incompatibly.
- Unfinished spans or exporter failures.
- Queues, limits, or errors at the Agent.
- Downstream processing and storage policies.

The phrase "whole-trace sampling" refers to the policy unit and consistency goal, not a complete delivery guarantee overriding all failure conditions.

### Entry service can decide downstream data

If `checkout` receives a remote decision from `gateway`, changing a rule on `checkout` may not produce an independent selection for the entire trace. You must understand entry points, remote context, and tracer mechanics.

Do not calculate kept shares by multiplying rates across all services if actual decisions are not independent.

## 5. Keeping individual spans solves a narrower need

Suppose most payment traces have many repetitive spans, yet a rare operation needs more reliable visibility. With a tracer supporting single-span sampling, matching spans can be selected from traces not kept by the trace-level decision.

The purpose is to preserve evidence of that operation, rather than forcing all traces containing it to be kept in full in the same way.

A logical outcome might be:

```text
Trace T not kept in full per trace-level decision.

Span still selected individually:
payment-api: a critical payment operation.

Other spans:
Not automatically guaranteed to export alongside just because this span was selected.
```

Keeping individual spans can increase coverage for questions about a specific operation. It does not automatically recreate spans that were not sent.

### When it may be worth considering

- A rare operation with high investigative value.
- A dependency or internal step needing extra data.
- A team needs samples of a specific operation without raising total trace volume proportionally.

Before choosing, identify the operation and attributes to retain and which context will be missing. Do not treat this as getting all benefits of a full trace for the volume of one span.

## 6. Volume example: keeping traces and supplementing spans

Assumptions for hand calculation:

- 1,000 traces, each with strictly 10 spans.
- Trace-level sampling selects 100 traces.
- In the remaining 900 traces, each has strictly one span matching the single-span policy.
- The single-span policy keeps 10% of those 900 spans in expectation.
- No data loss, limits, or other mechanisms in the example.

Conceptual result:

```text
Trace-level selected portion:
100 × 10 = 1,000 spans.

Supplementary span portion:
900 × 1 × 0.1 = about 90 spans in expectation.

Total:
About 1,090 spans.
```

The number 90 does not mean 90 additional complete traces, nor does it mean those traces still have all 10 spans.

### Do not double-count trace-kept portions

In a model where single-span sampling only supplements the portion not kept at the trace level, the 100 target spans inside the 100 already-selected traces should not be counted again as 100 separate exports.

Actual mechanics and applicability scope must be verified per tracer. If the topology also has multiple exporters or duplicate senders, that is a separate issue to inspect.

### Expectation is not a guaranteed count

Sampling rates can yield variable results on small sets. Algorithms and limits can make results differ from simple calculations.

Use tables to understand scale and units; measure actual ingestion volume to evaluate deployments. Do not infer billing directly from modeled span counts.

## 7. A single-span rule requires matching tracer capabilities

An illustrative configuration shape for a Datadog tracer supporting the corresponding syntax:

```text
DD_SPAN_SAMPLING_RULES=[{"service":"payment-api","name":"payment.confirm","sample_rate":1.0}]
```

The intent is to select spans belonging to the matching service and operation name per rule semantics. `payment.confirm` is an assumed operation name; it is not a resource URL and not an operation guaranteed to be created automatically by the tracer.

Before applying, confirm:

- Do the tracer and version support single-span sampling?
- On which traces or spans is the rule evaluated?
- What are the actual `service` and `name` on the span?
- How are matching conditions, wildcards, and rule ordering supported?
- Do rate limits or other caps alter the effective rate?
- Is configuration effective in the right process?

This is a structural example, not a universal configuration set across all languages. An SDK that does not read this variable will not change automatically just because the environment contains the JSON string.

### A 1.0 rate is not an end-to-end guarantee

Selecting every matching span within rule scope does not eliminate exporter, limit, network, ingestion, or retention errors. Nor does it prove all real operations are instrumented.

Do not interpret `sample_rate:1.0` as a promise that all product requests will always be searchable later.

## 8. Span-based retention is a post-ingestion decision

Suppose a span has reached Datadog ingestion and is within the near-real-time observation scope via Live mechanisms. A retention policy can select that span to index based on conditions and product capabilities.

```text
Ingested span
→ evaluate appropriate retention policy
→ select data to index
→ historical search within the corresponding retention period.
```

It cannot fix earlier steps:

```text
An uninstrumented method.
An unexported trace.
An individual span not selected or lost before ingestion.
```

If the span does not arrive, downstream retention does not have that record to select.

### Selecting spans and viewing trace context

A product may keep or display additional context of related traces per its mechanisms. You must check which parts are kept, for how long, and which parts can be searched independently by attributes.

Do not infer:

```text
Opening a span shows the trace tree
→ every span in the tree has the same index status and independent searchability.
```

Nor infer the reverse, that just one indexed span guarantees the UI cannot show any additional context. Confirm the actual behavior of the dataset in use.

## 9. Three scenarios not to lump together as "sampling lost the trace"

| Scenario | What happened | Direction to check |
| --- | --- | --- |
| Trace-level did not select, one span kept individually | Supplementary operation set exists, not full trace by default | Tracer rules and context of remaining span |
| Span appeared in Live but not in historical index | Might not be selected by retention or outside retention scope | Index policy at data timestamp, time range, and query |
| Span missing from both scopes | Might not be created, not exported, wrong destination, or pipeline error | Instrumentation, source decision, export, Agent, and ingestion |

Do not tweak retention to solve an operation that does not generate spans. Do not change an API key to solve a rule matching the wrong operation name.

Record the last hop with evidence, then inspect the next hop.

## 10. What conclusions does remaining context allow?

An individually kept payment span may contain:

- Service, env, and version.
- Operation and resource.
- Timestamp and duration.
- Errors or attributes per instrumentation.
- Trace ID, span ID, and corresponding parent reference.

It can support the statement: "this payment operation was observed to be slow or errored within that scope."

It does not by itself support:

- The incoming request ultimately failed.
- The user waited exactly the span's duration.
- There were no retries or fallbacks.
- The span was on the critical completion path.
- All siblings or the parent are still present.
- This is the root cause of the entire incident.

A parent ID is a reference, not the parent's data. When the parent is absent, do not fabricate a dummy span to make the tree look complete.

### Do not stitch traces just by same service and time

Two nearby requests can be independent. Use properly propagated context and actual retained data to determine relationships.

If propagation was lost, keeping individual spans can still help for local operations, yet does not restore relationships that were not properly recorded.

## 11. Incomplete trace trees and duration

If only one span remains, you do not fully know surrounding or parallel operations. Do not sum the durations of visible spans and call that end-to-end request time.

Even a relatively complete trace has nested and parallel spans. Those intervals are not independent numbers to sum.

### Gaps are not automatically CPU

If a parent remains but child spans were not kept or lack instrumentation, the invisible portion on the timeline could be:

```text
Internal processing.
Waiting on pools, network, or locks.
Uninstrumented operations.
Child data no longer in the observed set.
```

Do not call that portion self CPU time solely from a span-missing tree. Confirm view definitions and use supplementary data when checking root causes.

### An errored span is not necessarily the final error

An errored client attempt can be retried successfully. An errored background job might not immediately reflect in the HTTP code at intake.

Define the outcome to track and the data capable of proving it before aggregating.

## 12. Bias when computing rates from intentionally kept sets

Suppose the real system has 10,000 requests:

```text
9,900 successful requests.
100 errored requests.
True error rate per problem definition: 1%.
```

An assumed indexed set keeps all 100 errored requests but only 1% of successful requests, i.e., about 99 samples in expectation.

If calculated from the kept set:

```text
100 / (100 + 99) ≈ 50.25%.
```

50.25% describes the error-prioritized selected set in the example, not the true 1% error rate.

### Keeping individual spans also changes counting units

One trace may have three error spans from retries. Counting those three spans as three incoming requests would be wrong if the question is the count of failed logical requests.

Numerator and denominator must share the same unit, work set, window, and coverage. Do not take extra individual error spans divided by other representative trace-level samples to form a standard operational rate.

### Do not recover metrics with an arbitrary factor

If multiple rules, outcome-based sampling, caps, or data loss exist, there is no single simple rate to multiply back all counts.

Use weighting methods only when the data source and tool truly provide an appropriate model. Otherwise, use that set for sample investigation and use statistical data with the right contract for global questions.

## 13. Percentiles from slow-selected sets are not percentiles of all requests

If keeping only spans longer than a threshold or prioritizing a resource group, duration in the search set does not automatically represent the whole service.

A P95 computed on individually kept spans answers:

```text
What is the P95 of observations belonging to this set?
```

It does not yet answer:

```text
What is the P95 of all incoming requests?
```

Know where aggregated data on the service page or metrics comes from and what scope it covers. Do not assume every APM chart shares the same source as the span search list.

Similarly, a sample kept for errors is insufficient to prove error rates across all instances. Use context alongside representative statistics to determine impact scope.

## 14. When to prioritize whole-trace context

A decision to keep traces with related context has high value when the question requires:

- Understanding which services a request traversed.
- Inspecting retries, fallbacks, or execution branches.
- Distinguishing client wait from dependency-side processing.
- Reading parallel execution paths and join points.
- Checking propagation or context leaks.
- Identifying operations affecting request completion time.

This does not mean keeping every trace at all times. Appropriate coverage, budget, and verification capabilities are needed.

When a time-boxed investigation requires fuller context, select entry point scopes and supported policies rather than just raising a span rule on one node and expecting the whole tree to appear automatically.

## 15. When keeping individual spans can suffice for the question

Keeping individually can be useful if the specific goal is:

- Inspecting errors of a rare operation.
- Checking attributes of a well-instrumented step.
- Having more local samples to distinguish error types.
- Supplementing a defined coverage gap.

Missing context must be accepted or supplemented by other means.

For example, to know which error codes an operation emits, the span and corresponding logs can help. To confirm a user's payment failed because of that operation, data about the journey and final outcome is required.

### Both layers may be needed

A policy may keep representative trace samples for structure and supplement spans of a critical operation per supported capabilities. After ingestion, retention continues deciding historical data.

Each layer must be documented separately, avoiding statements like "kept 100% of payment" without stating whether that means all generated matching spans, all traces containing payment, or all indexed spans for what duration.

## 16. Verify with a lab flow using known data

Prepare a lab trace passing through A→B with a target operation on B. Both services have confirmed instrumentation and propagation.

Set up scenarios:

| Scenario | What to prove |
| --- | --- |
| Trace-level selects | Structure and expected spans are present in data scope |
| Trace-level does not select, span rule does not match | Behavior matches tracer mechanism, without assuming extra data |
| Trace-level does not select, span rule matches | Target span exported per supported mechanism; remaining context accurately documented |
| Span rule matches with a limit | Effective rate and limit telemetry are understood |
| Span ingested but retention does not select | Distinguish Live observation from historical |
| Retention selects one span type | Searchability and related context verified in practice |

No need to modify production or generate thousands of requests. A small set verifies logic; rate evaluation requires representative workloads and understanding variance.

### Markers and timestamps

Use dummy lab attributes with bounded values within test scope, recording UTC timestamps and permitted tracing IDs. Do not attach per-request IDs to custom metrics to check counts.

Clean up temporary sampling configs as planned when testing finishes. A lingering variable in a terminal can affect processes started later.

## 17. Check the three practical configuration layers

### At the tracer

- Is the rule supported by the version and loaded into the right process?
- Do service, operation, and attribute names match real data?
- How are remote trace decisions handled?
- Which set do single-span rules supplement?
- Do caps, queues, or exports affect it?

### At the Agent and ingestion path

- Is data received from the right source within the test window?
- Are there processing or forwarding errors?
- Are site, organization, and endpoint correct?
- Is any data dropped unexpectedly?

### At retention and search

- Which policy was effective when the span was processed?
- Is the query searching Live or indexed data?
- Do timestamp, service, env, and operation match?
- Was there enough processing time and is it still within retention?
- Does the user have necessary permissions and scope?

Do not print entire environments or secrets to compare configs. Use references and only necessary non-secret values.

## 18. Reading results when only part of a trace is visible

A short log entry might read:

```text
Saw target span in B.
Trace ID and parent reference are preserved.
Parent or siblings not seen in current view set.
Trace-level decision and span rule align with individual retention model.
No evidence yet regarding request A's outcome.
```

Next steps depend on the question:

- If checking operation B, read attributes and errors of that span.
- If needing A's outcome, find available A data or run an appropriate trace-level test.
- If suspecting broken propagation, compare context at boundaries and configs.
- If suspecting retention, check the same span across search scopes.

Do not label it "orphan due to bug" solely because the parent is absent from the kept set. Nor use single-span sampling as the default explanation without confirming the rule is in effect.

## 19. Usage and overhead must be measured separately

Trace-level sampling and supplementary span-level selection can produce different data volumes. Span size, attributes, errors, spans per trace, and limits all play a role.

Evaluate:

```text
Real workload.
Spans generated and exported by source.
Ingested data per system-provided units.
Indexed portion and retention duration.
Application and Agent resources.
Investigative value still met.
```

Reducing full traces can cut context without reducing span-creation cost at the source by the same ratio. Supplementing individual spans can increase ingestion volume even though the goal is avoiding raising full traces.

Do not infer billing from a rule name or visible trace count. Use actual usage and product models.

### Sensitive data still needs policy enforcement before the right boundary

Sampling does not guarantee a forbidden field will not leak out. Even a single span can contain tokens, URLs, or sensitive payloads.

Restrict data at the source and process per policy. Do not use a field not being indexed as proof it was never ingested.

## 20. Changing policies and history

When changing rules:

1. Record goals and tracer or service scope.
2. Save a reversible configuration contract per process.
3. Verify compatibility and rule ordering.
4. Apply to a small scope.
5. Generate new data with known trace structure.
6. Confirm volume, context, and searchability.
7. Check dependent dashboards, monitors, or queries.
8. Watch usage and data errors.
9. Record before/after timestamps.

A new rule does not create spans that were never exported. New retention does not restore previously unindexed history.

If a specialized historical processing mechanism exists, confirm its source and support conditions separately. Do not build recovery expectations on a data store that was never retained.

## 21. Trace sampling and span retention contract template

```text
Investigation question:
Service / env / tracer / version:
Entry point and propagation:

Trace-level sampling:
- Decision point
- Conditions and rate
- Desired context scope

Single-span sampling if used:
- Target spans and matching conditions
- Trace set considered
- Rate and limits
- Acceptable missing context

Ingestion and Agent:
- Data path and errors to monitor

Post-ingestion retention:
- Selected spans and retention duration
- Independent searchability
- Trace context viewable per actual mechanisms

Fixtures, timestamps, and expected outcomes:
Evidence at each layer:
Statistical extrapolation limits:
Usage and overhead:
Activation timestamp and end conditions:
```

This template is a verification note, not a configuration schema. Do not enter credentials or user data into the record.

## 22. Thought exercise

A system has 1,000 traces, 10 spans per trace. Trace-level selects 100 traces. The team configures supplementing one payment span in each remaining trace at a 10% rate, then calls the result "keeping 90 additional full traces." Afterward, they use the error rate in the error-prioritized span set as the service-wide error rate.

Answer the following:

1. In the assumed model, how many spans come from the trace-level portion?
2. What is the expected supplementary span count, and why is it not equivalent to full traces?
3. What data is still missing to know the final checkout outcome?
4. How can the error rate from the intentionally kept set be biased?
5. How does a tracer rule differ from a post-ingestion retention filter?
6. If a span appears in Live but not in history, which conditions must be checked?
7. If spans are not created at the source, can downstream policies recover them?
8. Which tests confirm parent references, span IDs, and context remain accurate?

A satisfactory response keeps trace/span units straight, separates selection stages, and does not infer the entire journey from a single remaining operation.

## 23. Self-check

1. Which three questions must be asked when a document says "keep data"?
2. What contextual benefit does trace-level sampling aim for, and what does it not absolutely guarantee?
3. Under what circumstances does single-span sampling supplement data per supported mechanisms?
4. Why do trace IDs and parent IDs not contain the data of missing spans?
5. How does keeping spans for ingestion differ from keeping spans for indexing?
6. How does displayed context differ from independent searchability of individual spans?
7. Why does an error- or slow-prioritized set not automatically represent all requests?
8. Which metrics must be kept separate when evaluating cost and overhead?
9. What evidence confirms a new policy answers investigation questions without overpromising whole traces?

Answer using a concrete trace, target span, and decision stage under discussion. Choosing the right unit preserves necessary evidence, controls data volume, and makes clear which parts of context are no longer present to draw conclusions from.