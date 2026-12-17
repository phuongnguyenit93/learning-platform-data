# Distinguishing Inclusive Time and Exclusive Time When Interpreting Cost

Within module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, this lesson explains how to read span durations to separate time belonging to the operation itself from time consumed by child operations. Jaeger v2 ingests traces via OpenTelemetry/OTLP, processes data in the Collector pipeline, stores it, and provides a query UI. When viewing a trace with nested or parallel spans, reading individual span durations and summing them can produce wrong conclusions about cost.

Two concepts must be distinguished: **inclusive time** and **exclusive time**. Inclusive time is the entire interval a span exists, including intervals while child spans are running. Exclusive time is the portion of a span's interval not covered by direct child spans. These two metrics answer different questions: how long an operation took in real time, and how much time is not yet attributed to an instrumented child operation.

## 1. What Does Span Duration Reflect?

A span has a start time, an end time, an operation name, context, attributes, and relationships to other spans. Duration is the difference between end time and start time:

\[
D_{\text{span}} = t_{\text{end}} - t_{\text{start}}
\]

Duration represents elapsed wall-clock time. It may include CPU execution time, I/O wait, lock wait, waiting for another service's response, scheduler delay, or wait intervals not instrumented as separate spans.

Consequently, a 2-second span does not mean a thread used CPU continuously for 2 seconds. If a span wraps an HTTP call, most of its duration may be network wait or server-side processing. If a span wraps a database operation, duration may include connection pool wait, query execution, and receiving results, depending on where instrumentation sits.

When opening a trace in the Jaeger UI, the timeline shows the relative start time and duration of each span. Parent-child relationships show which spans sit within the scope of another span. To interpret cost accurately, read both the span tree and the timeline; looking only at a duration list while ignoring time placement can double-count overlapping execution segments.

## 2. Inclusive Time

A span's inclusive time is the total time from when the span starts until it ends:

\[
T_{\text{inclusive}}(S) = t_{\text{end}}(S) - t_{\text{start}}(S)
\]

This interval includes the time of child spans nested inside the parent span. For instance, a checkout business span lasts 1.2 seconds and calls the payment service for 800 ms. Checkout's inclusive duration remains 1.2 seconds, within which the 800 ms payment operation already resides.

Inclusive time is useful when you need to know:

- How long a request or business operation took from the caller's perspective.
- Which span breaches an SLO or shows increased duration compared to baseline.
- Whether a dependency increases the completion time of the parent operation.
- Whether a branch's interval lies on the request's critical path.

Do not sum the inclusive durations of a parent span and child span to calculate total request time. If checkout takes 1.2 seconds and payment takes 800 ms, the sum of 2 seconds adds two nested intervals rather than reflecting actual request time.

## 3. Exclusive Time

A span's exclusive time is the portion of the span's lifetime not covered by its direct child spans. Conceptually:

\[
T_{\text{exclusive}}(S)
=
T_{\text{inclusive}}(S)
-
T_{\text{covered-by-direct-children}}(S)
\]

The subtracted portion must be the **union of direct child span intervals**, not the sum of individual child durations. When two child spans run in parallel or overlap, any shared instant is subtracted only once.

Simple example:

~~~text
checkout.submit        [0 ms -------------------------- 1200 ms]
└── payment.authorize       [200 ms ------------ 1000 ms]
    └── HTTP request         [220 ms ---------- 980 ms]
~~~

The checkout span has an inclusive time of 1,200 ms. Direct child span `payment.authorize` covers 800 ms, leaving checkout with an exclusive time of 400 ms. The HTTP span is a child of `payment.authorize`; do not subtract the HTTP span again from checkout because the entire HTTP interval already lies inside the payment span.

For `payment.authorize`, inclusive time is 800 ms and the direct HTTP span covers 760 ms. The exclusive time of `payment.authorize` is 40 ms. Every span has its own exclusive time based solely on its direct children.

Exclusive time is useful for finding where unaccounted time remains outside instrumented child operations. A parent span with high exclusive time may be doing internal processing, waiting on an uninstrumented component, or incurring framework overhead. It is a signal for further investigation, not direct proof of CPU time.

## 4. Computing the Union of Child Intervals Instead of Summing Raw Durations

Suppose a root span lasts 1,200 ms and has four direct child spans:

| Child span | Relative start | Relative end | Duration |
|---|---:|---:|---:|
| checkout.validate | 0 ms | 200 ms | 200 ms |
| inventory.reserve | 150 ms | 650 ms | 500 ms |
| payment.authorize | 500 ms | 900 ms | 400 ms |
| order.persist | 950 ms | 1,150 ms | 200 ms |

The raw sum of child durations is:

\[
200 + 500 + 400 + 200 = 1,300\ \text{ms}
\]

This number exceeds the parent span's duration because the child spans overlap. To compute the covered time, merge the intervals:

- checkout.validate: [0, 200]
- inventory.reserve: [150, 650]
- payment.authorize: [500, 900]
- order.persist: [950, 1,150]

The first three intervals overlap and merge into [0, 900], which has a length of 900 ms. The last interval is 200 ms long. Total time covered by direct child spans is 1,100 ms.

\[
T_{\text{exclusive}} = 1,200 - (900 + 200) = 100\ \text{ms}
\]

<text>In this example, the root span's exclusive time is 100 ms. Summing raw child durations and subtracting from the parent would produce a negative, invalid result because overlapping segments were counted multiple times.</text>

### Interval Merging Rule

To calculate accurately, take each direct child span's interval, clamp it to the parent span's bounds, sort by start time, and merge intersecting or adjacent intervals.

~~~text
parent = [parent.start, parent.end]
intervals = []

for each direct child:
    start = max(child.start, parent.start)
    end   = min(child.end, parent.end)

    if end > start:
        intervals.add([start, end])

sort intervals by start

covered = 0
current = first interval

for next interval:
    if next.start <= current.end:
        current.end = max(current.end, next.end)
    else:
        covered += current.end - current.start
        current = next interval

covered += current.end - current.start
exclusive = parent.duration - covered
~~~

Clamping intervals to the parent span ensures only time within the analyzed span is subtracted. If data contains a child span starting before or ending after its parent, investigate instrumentation lifecycle and context relationships. Time outside the parent's bounds cannot be subtracted from the parent's duration.

The algorithm requires timestamps in consistent units and the same reference frame. When computing from exported trace data, use span timestamps normalized to a single unit such as nanoseconds or milliseconds. Avoid rounding individual intervals before merging, as rounding errors can accumulate.

## 5. Nested Spans and Parallel Spans

In sequential traces, child spans normally sit strictly within the parent span with little overlap among sibling spans. In asynchronous systems, a parent span can launch multiple tasks in parallel, causing child spans to overlap in time.

Example:

~~~text
checkout.submit             [0 ms ------------------- 1000 ms]
├── inventory.reserve       [100 ms -------- 700 ms]
└── payment.authorize       [300 ms -------- 900 ms]
~~~

The two child spans have durations of 600 ms and 600 ms, totaling 1,200 ms. However, their interval union is [100, 900], which is only 800 ms. The parent's inclusive time is 1,000 ms; its exclusive time is 200 ms.

You cannot infer the request took 1,200 ms by adding both branches. Both branches run in parallel and overlap in time. Request duration is determined by the start and end timestamps of the span representing the request, not by the sum of branch durations.

Distinguish clearly:

- **Wall-clock time:** elapsed time from the start to the end of an interval.
- **Exclusive time:** time of a span not covered by direct child spans.
- **Aggregate span time:** sum of durations or exclusive times across many spans, which can exceed actual request duration when parallel execution occurs.
- **CPU time:** actual CPU time used by a thread or process; tracing spans do not provide this metric directly.

To evaluate CPU, use runtime metrics or a profiler. To see which branch delays the request, analyze the timeline and critical path. Exclusive time helps pinpoint processing not broken out into child spans, but it does not replace profiling.

## 6. How to Read the Timeline in Jaeger v2

When opening a trace in Jaeger UI, start from the root span or server span representing the request. Note its duration, then expand child spans in chronological order. UI builds display the span tree, timeline bars, and duration figures; exact presentation varies by version and distribution.

Reading workflow:

1. Identify the span representing the request or business operation.
2. Record its inclusive duration.
3. Locate direct child spans and each span's start/end positions on the timeline.
4. Identify overlapping intervals and parallel branches.
5. Merge direct child intervals to estimate covered time.
6. Compute the remainder as the parent span's exclusive time.
7. Repeat the calculation on child spans with large durations to find self time at deeper levels.

Not every Jaeger UI version displays exclusive time as a dedicated column. If the interface only shows duration and the timeline, compute it from span timestamps in retrieved or exported trace data. Preserve parent span ID relationships to select only direct child spans, avoiding subtracting descendants multiple times.

When comparing two traces, use the same service, operation, and request type. A trace with more spans is not necessarily slower; a trace with fewer spans is not necessarily cheaper. Compare inclusive duration, estimated exclusive time, branch structure, and downstream spans to find meaningful differences.

## 7. Example Analysis of a Slow Checkout Request

Suppose root span `checkout.submit` lasts 1.8 seconds. The timeline shows:

~~~text
checkout.submit                  1800 ms
├── checkout.validate             120 ms
├── inventory.reserve             500 ms
│   └── HTTP inventory             450 ms
├── payment.authorize             1100 ms
│   ├── HTTP payment               900 ms
│   └── payment.audit              250 ms
└── order.persist                  180 ms
~~~

Checkout's direct child spans are validate, inventory, payment, and persist. Do not subtract HTTP inventory, HTTP payment, or payment.audit directly from checkout because they are descendants of other child spans.

Suppose the relative intervals of the four direct child spans are:

| Direct child span | Time interval | Duration |
|---|---|---:|
| checkout.validate | [0, 120] ms | 120 ms |
| inventory.reserve | [120, 620] ms | 500 ms |
| payment.authorize | [620, 1,720] ms | 1,100 ms |
| order.persist | [1,620, 1,800] ms | 180 ms |

Payment and order.persist overlap from 1,620 to 1,720 ms. The union of child intervals covers the full [0, 1,800] ms. Thus, `checkout.submit` has 0 ms exclusive time at this example's resolution.

This does not mean checkout consumed zero CPU. It only indicates the entire duration of the checkout span is covered by direct child spans. To find the slow segment, analyze `payment.authorize` next. Within its 1,100 ms, HTTP payment takes 900 ms and payment.audit takes 250 ms. If these two spans overlap, merge their intervals before computing `payment.authorize`'s exclusive time.

If `payment.audit` is a direct child of `payment.authorize` and lies completely within HTTP payment, the covered interval remains 900 ms rather than 1,150 ms. `payment.authorize` has 200 ms exclusive time. Next, inspect the HTTP payment span to separate client-side vs. server-side time, then inspect traces in the payment service.

This example shows why exclusive time calculation requires the right relationship level. Subtracting descendant spans from the root span when their parent spans already cover them subtracts time twice.

## 8. Interpreting Exclusive Time Correctly

High exclusive time can indicate several situations:

- The service performs heavy internal processing not instrumented as child spans.
- There are unmodeled waits or synchronous operations.
- Framework or middleware spends time outside created child spans.
- Instrumentation is missing on a dependency, so call time has no separate span.
- Child spans do not cover the full actual lifecycle of the operation.

Low exclusive time also does not mean the service incurs no cost. If the parent operation primarily orchestrates downstream calls, its interval may be almost completely covered by child spans. The cost still exists in those downstream services.

Do not interpret exclusive time as CPU time or pure compute time. A parent span may wait on I/O without a child span representing that I/O; that wait still counts toward exclusive time. To separate CPU, network, queue, and locks, combine traces with metrics, logs, profilers, or specialized telemetry.

When aggregating exclusive time per service, state clearly that it is the sum of self times across selected spans. If a service handles many concurrent requests, total exclusive time in one minute can exceed 60 seconds because it sums across multiple requests or workers, not system wall-clock time.

## 9. Common Calculation Pitfalls

| Mistake | Why it is wrong | How to handle it |
|---|---|---|
| Summing parent and child span durations | Nested intervals are counted twice | Use inclusive duration for end-to-end view and exclusive time for self cost |
| Summing overlapping child span durations | One interval may belong to multiple parallel branches | Take the union of direct child intervals |
| Subtracting both child spans and all descendants from parent | Descendants already lie inside child spans | Subtract only the union of direct children |
| Calling exclusive time CPU time | Exclusive time can still include uninstrumented waits | Use profiler and CPU metrics for CPU analysis |
| Treating span links as parent-child relationships | Span links express association, not nested intervals | Use only parent span ID relationships to compute covered time |
| Ignoring child spans extending outside parent bounds | Child extending past parent lifecycle signals lifecycle or clock issues | Clamp intervals when computing and investigate instrumentation |
| Comparing traces across different operations or environments | Workload differences invalidate comparison | Compare the same service, operation, and equivalent request class |

A special case is a child span ending after its parent span. If the parent span is meant to represent the entire request, check whether the parent ended prematurely. For tasks detached from the request, you may need a separate trace or span connected via a span link rather than artificially stretching the parent span.

Host clocks can also drift. Distributed traces use timestamps from multiple processes and hosts; clock skew can make a child span appear to start before its parent or end after its parent. Synchronize node clocks and verify timestamps before concluding abnormal execution order. Interval merging is only meaningful when timestamps are sufficiently consistent.

## 10. Workflow for Cost Investigation with Traces

Apply this workflow when an endpoint slows down or processing cost rises:

1. Locate representative traces by service, operation, and alert time window.
2. Pick traces near p95 or in the abnormally slow bucket; record Trace ID and environment.
3. Open the root span and record its inclusive duration.
4. List direct child spans and obtain each span's start and end timestamps.
5. Merge child intervals to calculate covered time and the parent's exclusive time.
6. Select child spans with large inclusive durations and repeat the calculation at that level.
7. Identify the branch governing request time while distinguishing sequential from parallel branches.
8. Correlate spans with high exclusive time against logs, metrics, database telemetry, or profilers.
9. Repeat across multiple traces of the same operation to confirm the pattern recurs.
10. Document uninstrumented spans or abnormal time gaps to improve telemetry coverage.

A single trace forms a hypothesis, not broad proof. Compare multiple traces and combine latency, throughput, error rate, queue depth, connection pool, and CPU metrics. Jaeger tells you when instrumented operations ran and how they connect; supplementary data explains why they took time.

## 11. Time Interpretation Checklist

- [ ] Identified the correct root span or request-representing span.
- [ ] Understood inclusive time as the entire lifetime of the span.
- [ ] Computed exclusive time from the union of direct child span intervals.
- [ ] Merged overlapping child spans before subtracting.
- [ ] Avoided subtracting descendant spans already covered by direct children.
- [ ] Avoided mistaking span links for parent-child relationships.
- [ ] Clamped child intervals to parent bounds during calculation.
- [ ] Distinguished parallel execution from sequential time.
- [ ] Avoided misinterpreting exclusive time as CPU time.
- [ ] Verified timestamps, time units, and cross-host clocks.
- [ ] Compared traces against requests of the same service, operation, and workload.
- [ ] Correlated findings with metrics, logs, or profilers when needed.

Inclusive time shows how long an operation took in real time; exclusive time shows the portion of the interval not covered by direct child spans. By merging overlapping intervals properly and reading span relationships level by level, operators avoid double-counting durations, spot uninstrumented processing, and pinpoint branches needing deeper investigation in Jaeger v2.
