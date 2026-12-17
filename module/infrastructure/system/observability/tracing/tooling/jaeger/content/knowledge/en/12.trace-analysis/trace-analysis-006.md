# Analyzing the Critical Path of End-to-End Request Latency

The latency of a distributed request is the time from when the root operation starts until it completes. During that interval, the application may call multiple services, query databases, wait on message brokers, or run multiple branches in parallel. Summing the durations of all spans usually produces a figure much larger than the time the user actually waited.

The **critical path** is the chain of dependent work and wait intervals that determines when the request completes. Critical path analysis helps identify which part truly limits end-to-end latency, which parts run in parallel, and which parts can be optimized without making the request any faster yet.

In Jaeger v2, traces provide the timeline, span durations, parent-child relationships, attributes, and events for critical path analysis. Jaeger lets you observe the data; the analyst still needs to understand the application's dependency relationships to identify which branch actually blocks the final result. A long span or one with many child spans does not automatically mean it lies on the critical path.

## 1. End-to-End Request Latency and the Critical Path

The root span normally represents the top-level instrumented request or operation. The observed latency of the root span is computed as:

\[
L_{\text{request}} = t_{\text{end,root}} - t_{\text{start,root}}
\]

This is how long the span existed, which does not necessarily equal the entire time perceived by the user. If instrumentation starts after the request enters the system or ends before the response finishes sending, the root span will not cover that entire journey. Choose appropriate operation boundaries when instrumenting.

Within a request, child operations can:

- Run sequentially: a subsequent operation starts only after the previous one completes.
- Run in parallel: multiple branches run simultaneously and the request waits for one or more branches to complete.
- Run asynchronously: a message is sent and a consumer processes it later, potentially outside the original request's wait time.
- Wait on resources: threads wait on locks, connection pools, queues, network, or schedulers even without corresponding child spans.

The critical path is the longest dependency path from start to completion of the operation. For parallel branches where the request must wait for all of them, the branch finishing last determines when execution can continue. Shorter branches still consume resources but do not add their full duration to end-to-end latency.

~~~text
Root request: POST /checkout
  |
  +--> Validate request (25 ms)
  |
  +--> Inventory lookup (310 ms) --------+
  |                                      |
  +--> Pricing lookup (180 ms) ----------+--> Payment (410 ms) --> Serialize
                                                                |
                                                                v
                                                           Response
~~~

In this example, Inventory and Pricing run in parallel. If checkout requires both results before payment, the request must wait for the slower Inventory branch. Optimizing Pricing from 180 ms down to 100 ms does not reduce total request latency while Inventory still takes 310 ms. Optimizing Inventory can directly impact the critical path.

## 2. Inclusive Duration and Exclusive Time

Jaeger displays a span's duration from its start time to its end time. This is **inclusive duration**: the time including child spans nested within its interval.

For example, a root span lasts 850 ms and has a child database span lasting 300 ms. The root's duration remains 850 ms; you cannot add 850 + 300 and conclude the request took 1,150 ms. The child span already sits inside the root's interval.

**Exclusive time** (also called self time in some analysis tools) is the portion of a span's time not covered by direct child spans. When a span has multiple overlapping child spans, you must subtract the length of the union of child intervals, not sum individual child durations and subtract, because doing so would subtract the same time interval multiple times.

For a span \(S\) with interval \([s_S,e_S]\), the set of child intervals is clipped to the parent's bounds:

\[
I_i = [s_i,e_i] \cap [s_S,e_S]
\]

Exclusive time is estimated as:

\[
T_{\text{exclusive}}(S)
= (e_S-s_S) - \left|\bigcup_i I_i\right|
\]

Where \(\left|\bigcup_i I_i\right|\) is the total length of the union of direct child span intervals after removing overlaps.

Exclusive time is not the same as CPU time. This portion can include synchronous processing, waiting on locks, waiting on connection pools, scheduling, network, or wait time for which the application has not created child spans. To distinguish CPU from waiting, combine runtime metrics, profilers, logs, and finer-grained instrumentation.

## 3. Reading the Timeline to Identify Sequential and Parallel Operations

In the Jaeger UI, open a trace and inspect the timeline/Gantt chart:

1. Identify the root span and note its start time, end time, and duration.
2. Expand the span tree to inspect child spans across services.
3. Compare start and end timestamps of sibling spans.
4. Spot spans running back-to-back and spans with overlapping intervals.
5. Check whether the parent span waits on the results of child branches by checking application logic.
6. Open long or unusual spans to read attributes, events, and errors.

Common visual cues:

| Timeline shape | Initial interpretation |
| --- | --- |
| Child spans follow sequentially with little or no overlap | Operations may be running sequentially |
| Multiple child spans start closely together and overlap | The application is likely running operations in parallel |
| Long root span with few child spans | Missing instrumentation, wait time in parent code, or resource contention |
| One child span takes almost the entire root duration | That branch likely lies on the critical path |
| Large gap between two child spans | Parent processing, scheduler wait, retry, or an uninstrumented step |
| Child span has a large duration but finishes early | Likely a parallel branch that does not govern completion time |

The timeline only reflects recorded span timings and structure. It does not by itself prove whether two operations have a business dependency. For instance, two child spans with back-to-back timestamps could be independent tasks run sequentially by a scheduler; conversely, overlapping spans might belong to branches that do not require each other's output. Combine handler code or workflow knowledge to confirm dependencies.

## 4. Example Critical Path Calculation for a Checkout Request

Suppose root span **POST /checkout** lasts 850 ms. The timeline has the following child spans:

| Span | Relative interval | Duration | Relationship |
| --- | ---: | ---: | --- |
| Validate request | 10–35 ms | 25 ms | Runs before dependencies |
| Inventory lookup | 40–350 ms | 310 ms | Parallel with Pricing |
| Pricing lookup | 45–225 ms | 180 ms | Parallel with Inventory |
| Payment authorize | 360–770 ms | 410 ms | Starts after Inventory and Pricing complete |
| Serialize response | 790–820 ms | 30 ms | Runs before returning response |

The child span intervals cover a total of 775 ms. The remaining 75 ms belongs to the root span's exclusive time, comprising segments before, between, and after the child spans. Those segments may be checkout processing, orchestration, and waits not instrumented as child spans.

Because Inventory and Pricing run in parallel, only the slower branch determines when this dependency group completes. Critical path in this example:

\[
T_{\text{critical}}
= 75 + 25 + \max(310,180) + 410 + 30
= 850\text{ ms}
\]

Pricing takes 180 ms but finishes before Inventory. Reducing Pricing to 100 ms keeps the critical path at 850 ms. Reducing Inventory from 310 ms to 200 ms saves an estimated 110 ms. Reducing Inventory to 150 ms makes Pricing the slower branch, yielding a new critical path:

\[
75 + 25 + \max(150,180) + 410 + 30
= 720\text{ ms}
\]

This example assumes the request waits for both Inventory and Pricing, that operation groups are chained sequentially as described, and that the exclusive time lies on the request's orchestration flow. In a real system, verify dependency conditions before applying this calculation.

## 5. From Span Tree to Dependency Graph

Traces are usually displayed as a parent-child span tree, yet distributed execution can be a more complex dependency graph:

- An operation can spawn multiple parallel branches.
- A consumer can process a batch containing many messages.
- A span can hold links to multiple other span contexts.
- Asynchronous work can start after the root request has already ended.
- Multiple services can participate in a fan-in or fan-out step.

To find the critical path accurately, construct a **dependency DAG** (directed acyclic graph) from operations and real causal relationships. Each node represents non-overlapping work or wait intervals; edges represent which operation must finish before another can proceed.

In a time-weighted DAG, the critical path is the path with the largest total weight from start to completion. Parent-child relationships and span links are key evidence for building relationships, but not every link is a blocking dependency. A link may indicate origin or correlation without meaning the current span had to wait for the linked span to finish.

Analysis workflow:

1. Identify the root operation and the conditions for it to return a result.
2. List the operations required for that result.
3. Group operations by sequential, parallel, fan-in, or asynchronous relationships.
4. Separate inclusive duration from exclusive time so parent-child time is not double-counted.
5. Identify which branches the root waits on and which branch dictates completion time.
6. Sum the longest path over those dependencies and cross-check against root duration.

If the critical path sum is significantly smaller than root duration, look for uncaptured wait time, missing instrumentation, scheduler delays, or clock skew. If the calculation exceeds root duration, you may have double-counted nested spans, summed parallel branches, or misunderstood dependency relationships.

## 6. Distinguishing Processing Time from Wait Time

A span lasting 500 ms does not necessarily burn 500 ms of CPU. It may be waiting on an external dependency or resource for most of that time.

When opening a long span in Jaeger, inspect:

- Attributes for dependent systems, operations, endpoints, status codes, and timeouts.
- Events marking retries, fallbacks, cache misses, or internal milestones.
- Whether child spans capture RPC calls, database queries, or queue operations.
- Gaps between child spans and the parent's exclusive time.
- Runtime metrics such as CPU, GC pauses, thread pools, connection pools, and queue depth at the same timestamp.

For example, the **inventory.reserve** span takes 600 ms. If its child database span takes only 40 ms, the remaining 560 ms may be connection acquisition wait, lock contention, retries, or uninstrumented logic. Check connection pool metrics and logs with the same trace context before optimizing the database query.

A gap between two spans is not necessarily an error. It can be execution time in uninstrumented code. Add child spans at meaningful boundaries if you need clearer separation of steps, while avoiding spans for every tiny function that bloat traces and make them unreadable.

## 7. Fan-Out, Fan-In, and Parallel Work

Fan-out happens when a request launches multiple branches, such as fetching inventory, pricing, and promotions simultaneously. Fan-in happens when the request waits for or aggregates results from those branches.

If the request waits for all branches, the group's latency is roughly the last-finishing branch plus orchestration overhead:

\[
T_{\text{fan-in}} \approx \max(T_1,T_2,\ldots,T_n)
\]

If the request only requires a minimum number of responses, such as waiting for two out of three replicas, the critical path depends on the second branch to complete rather than necessarily the slowest one. If the request uses timeouts and fallbacks, the completion condition can shift when a timeout fires.

During analysis:

- Determine whether the request waits for all branches, a specific branch, or a quorum.
- Locate the latest-finishing branch among required branches.
- Check whether retries slowed down a branch or introduced extra sequential attempts.
- Check whether a slow branch actually blocks the response or merely runs in the background.
- Evaluate the impact on CPU, connection pools, and downstream services when increasing parallelism.

Parallelism can reduce latency while increasing concurrent load on dependencies. If many requests fan out concurrently to a database or connection-limited service, latency across all branches may rise due to contention. In that scenario, the critical path highlights shared bottlenecks rather than optimizing spans in isolation.

## 8. Asynchronous Work, Message Brokers, and Span Links

A message published during a request may be processed later by a consumer. If the request only needs publish acknowledgement, the consumer is not on the initial request's critical path. If the request waits for the consumer to complete before returning a response, message wait time and consumer processing may lie on the critical path.

Span links represent relationships between span contexts without by themselves proving a blocking relationship. When using Jaeger:

1. Inspect the producer span and the publish timestamp.
2. Locate the consumer span via trace context or link.
3. Determine whether the originating request finished before or after the consumer.
4. Check whether the application waits for acknowledgement or consumer results.
5. Only include queue/consumer time in the critical path if its result is genuinely required for the measured response.

Latency between publish and consume may be queue wait, consumer scheduling, or broker retention delay. Without a span describing the wait step, timestamp distance is only an indicator; combine broker metrics such as consumer lag, queue age, and retry counts.

## 9. Clock Skew Across Services

Distributed traces combine timestamps from multiple machines or containers. If host clocks are unsynchronized, the timeline may show a child span starting before its parent, two operations in an illogical order, or durations derived from timestamps that do not match reality.

When seeing negative intervals, abnormal overlaps, or illogical span ordering:

- Check time synchronization on nodes using NTP or chrony.
- Compare logs and metrics across services at the same timestamp.
- Use parent context and business relationships to establish causal order rather than relying solely on timestamps.
- Avoid computing queue delay between two hosts without evaluating clock skew.
- Check timestamp generation in applications and time conversions in collectors/storage.

Parent-child relationships or span links help represent causal relationships, but they cannot fix bad timestamps. Clock synchronization is a prerequisite for comparing timings across services.

## 10. Sampling and Missing Spans Distort the Critical Path

Critical path analysis is only reliable when the trace contains spans for key operations. If a service is uninstrumented, propagation breaks, or a processor drops spans, the timeline may show large gaps and cause analysts to attribute that time to the parent.

Head sampling decides whether to keep a trace as soon as the root span starts. If the trace is dropped, Jaeger has no data to analyze. Tail sampling can keep traces based on status or latency after receiving spans, but requires the Collector to collect spans of the same trace and wait long enough before deciding.

When analyzing a representative trace:

- Confirm that all critical services emit spans.
- Check that trace IDs stay consistent across HTTP/RPC/message contexts.
- Verify processors do not inadvertently drop spans or attributes needed for investigation.
- Cross-check request counts, spans accepted/exported, and exporter errors.
- Compare multiple traces for the same endpoint and load profile to avoid concluding from an outlier.

A trace missing spans can make the critical path look shorter than reality. Conversely, summing durations of nested spans or parallel branches can overestimate the critical path.

## 11. Workflow for Finding Bottlenecks with Jaeger

A practical investigation workflow:

1. **Select representative requests:** find slow traces by service, operation, time window, or error condition.
2. **Measure root latency:** record duration and confirm the root span covers the proper request boundaries.
3. **Identify mandatory branches:** read the span tree, links, and application logic to determine which dependencies block the response.
4. **Mark sequential vs. parallel:** compare span start/end times and verify dependency relationships.
5. **Estimate exclusive time:** remove time covered by direct child spans, accounting for overlaps so nothing is subtracted twice.
6. **Find the governing branch:** identify the chain or fan-in branch finishing last.
7. **Drill into long spans:** examine attributes, events, retries, timeouts, and dependencies.
8. **Correlate metrics:** check CPU, GC, connection pools, queue depth, network, and storage at the same time.
9. **Propose targeted changes:** prioritize branches on the critical path and estimate how many milliseconds can be saved.
10. **Re-measure:** compare p50, p95, p99, and traces after changes under comparable load.

The Jaeger UI provides the timeline and trace structure to support these steps. Do not assume every Jaeger version automatically computes or displays a canonical critical path number. For exact calculations or bulk analysis, export trace data and build a dependency DAG with dedicated analysis tooling; preserve timestamps, parent context, and links during export.

## 12. Example Optimization Prioritization Decision

Suppose checkout's critical path is:

| Component | Time on critical path |
| --- | ---: |
| Root span exclusive processing | 75 ms |
| Validate request | 25 ms |
| Inventory branch in parallel group | 310 ms |
| Payment authorize | 410 ms |
| Serialize response | 30 ms |
| **Total** | **850 ms** |

Pricing takes 180 ms, but runs in parallel and finishes before Inventory, so it is not added to the current critical path.

Optimization options:

- Reduce Pricing from 180 ms to 100 ms: no end-to-end latency reduction in the current state.
- Reduce Inventory from 310 ms to 250 ms: saves about 60 ms if other dependencies remain unchanged.
- Reduce Payment from 410 ms to 300 ms: saves about 110 ms.
- Reduce Inventory below 180 ms: Pricing then becomes the slowest branch in the parallel group; optimizing Inventory further will not speed up that group while Pricing stays at 180 ms.

This prioritizes based on response-time impact. Even so, an off-critical-path branch may still need optimization if it consumes heavy resources, drives up system load, or shifts onto the critical path under changing traffic.

## 13. Common Critical Path Analysis Mistakes

| Wrong conclusion | Why it is wrong | Remediation |
| --- | --- | --- |
| Sum root and all child span durations | Child spans are already inside the parent's inclusive duration | Use exclusive time and dependency relationships |
| Sum all parallel spans | Branches overlap in time | For required parallel branches, identify the branch finishing last |
| Longest span is always the bottleneck | The span may run in the background or not block the response | Verify dependencies and root completion criteria |
| Parent exclusive time equals CPU time | It also contains waits, scheduling, and uninstrumented work | Correlate profiler and runtime metrics |
| Links are always blocking relationships | Links only indicate association/causality | Verify whether the app waits on the linked span |
| Gaps between spans are network latency | May be parent processing, queue wait, or clock skew | Add instrumentation and inspect clocks/metrics |
| Trace with few spans means fewer steps | Sampling or processors may have dropped spans | Check sampling, propagation, and pipeline |
| Optimizing the shortest span speeds up the request | That span may not sit on the critical path | Prioritize operations governing completion time |

## 14. Practice Lab

Build a checkout service with root span **POST /checkout** and child spans **validate**, **inventory.lookup**, **pricing.lookup**, **payment.authorize**, and **serialize**. Configure Inventory and Pricing to run in parallel; Payment starts only after both complete. Send traces via OTLP to Jaeger v2.

Steps:

1. Find a successful trace and record root duration.
2. Use the timeline to identify sequential spans and parallel spans.
3. Calculate the root's exclusive time by subtracting the union of child intervals from root duration.
4. Identify the slower branch between Inventory and Pricing.
5. Compute the critical path along validate, the slowest parallel branch, Payment, Serialize, and the applicable exclusive time.
6. Increase Pricing latency while keeping it shorter than Inventory. Observe why root latency barely changes.
7. Increase Inventory latency beyond Payment, or make Payment slower. Identify which branch becomes the bottleneck.
8. Add a wait gap without a child span, then instrument the wait step to distinguish processing from waiting.
9. Correlate the trace with runtime metrics and check clock sync if timelines across services look inconsistent.

Learners succeed when they can explain root latency, inclusive duration, and exclusive time; distinguish sequential, parallel, and asynchronous execution; identify the branch governing response latency; and propose a change with measurable impact on the critical path.

## 15. References

- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): viewing traces, spans, and timelines in the Jaeger UI.
- [Jaeger v2.23 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): Jaeger v2 ingest, storage, and query model.
- [OpenTelemetry – Traces](https://opentelemetry.io/docs/concepts/signals/traces/): trace, span, parent-child, and context.
- [OpenTelemetry – Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): timestamps, span context, links, and span lifecycle.
- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/): trace relationships across service boundaries.
- [OpenTelemetry – Sampling](https://opentelemetry.io/docs/concepts/sampling/): impact of sampling on stored trace data.
