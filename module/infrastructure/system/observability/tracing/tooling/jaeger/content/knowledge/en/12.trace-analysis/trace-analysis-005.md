# Distinguishing Sequential Calls, Parallel Calls, and Wait Gaps

## Objectives and Context

A request typically performs several operations: validating input, calling other services, querying databases, reading caches, or publishing messages. When viewing a trace in Jaeger, spans are shown on a timeline with start times, end times, and parent-child relationships. This layout helps reveal which operations run back-to-back, which overlap, and where the request spends time waiting.

Reading the timeline accurately is vital when investigating latency. Summing the durations of all child spans can yield a figure much larger than actual request time because parallel branches overlap. Looking only at the longest parent span can mislead you into mistaking time spent in child spans for internal processing. Seeing a blank gap between two spans is also not enough to conclude network latency or queue delay: the application might simply lack instrumentation for that code block.

This lesson belongs to the **Trace Analysis** chapter of module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. The goal is to use timings and span relationships to distinguish sequential calls, parallel calls, and wait intervals; identify the critical path; and verify hypotheses using logs, metrics, and dependency data.

## How to Read Timing on a Span

Each span has a start time and an end time. Span duration is the difference between those two timestamps. In a parent-child pair, the child span usually sits inside the parent span's time window, though it does not necessarily occupy the entire window.

Key concepts to distinguish:

- **Start time:** timestamp when the operation started.
- **End time:** timestamp when the operation completed.
- **Duration:** time interval from start to end of the span.
- **Parent-child:** structural relationship between an enclosing operation and an operation invoked or executed inside it.
- **Overlap:** two or more spans whose time intervals intersect.
- **Gap:** a time interval on the timeline not described by any child span within the scope being viewed.
- **Critical path:** the dependency chain that determines when the request can complete.

For example, a parent span starts at 0 ms and ends at 500 ms. Two child spans run from 20 to 100 ms and from 120 to 400 ms, respectively. The parent's duration is 500 ms; the sum of the two child durations is 360 ms. The remaining time may include initialization, internal processing, uninstrumented wait gaps, or other operations not emitted as separate spans.

Do not assume a parent span's duration equals the sum of its child spans' durations. Child spans may execute in parallel, be nested, or cover only part of the work.

## Identifying Sequential Calls

Sequential calls occur when a later operation starts only after the previous operation finishes. On the timeline, child spans usually appear one after another with little or no overlap.

Example of a checkout request that must validate the cart, reserve inventory, and then calculate total charges:

```text
checkout-service  SERVER  POST /checkout
0 ms ------------------------------------------------------ 500 ms
  validate-cart       20 ms -------- 100 ms
  reserve-inventory                         120 ms ----------- 300 ms
  calculate-total                                             320 ms ----- 430 ms
```

In this example, `reserve-inventory` starts after `validate-cart`; `calculate-total` starts after reservation completes. These steps lie on the same dependency chain. If each step increases by 50 ms, request duration may increase by roughly 50 ms per step if nothing else changes.

To confirm calls are genuinely sequential:

1. Open the request's parent span in Jaeger.
2. Observe the start/end of each child span on the timeline.
3. Compare the end timestamp of the earlier span with the start timestamp of the next span.
4. Check code or logs to confirm the later operation depends on the earlier operation's result.
5. Check whether retries or backoff extended a span before the next step began.

Two back-to-back spans on the timeline do not automatically prove a logical dependency. A scheduler, connection pool, or CPU contention can cause a task to be scheduled later. Traces show observed order; code and logs establish true dependency.

## Identifying Parallel Calls

Parallel calls occur when a request launches multiple independent or concurrently executable operations. Child spans overlap in time on the timeline. The request usually only needs to wait for the slowest branch or a specific synchronization condition.

Example of a product page calling pricing and recommendation in parallel:

```text
product-api  SERVER  GET /product
0 ms -------------------------------------------------------- 500 ms
  load-product       20 ms ---- 100 ms
  pricing                         120 ms ---------------- 350 ms
  recommendation                  125 ms ------------------------ 470 ms
```

Both `pricing` and `recommendation` start close together and overlap. If the application waits for both results, completion time is governed by the branch that finishes later—here `recommendation` at 470 ms. You do not add pricing's 230 ms and recommendation's 345 ms to estimate request time; they run concurrently.

### Comparing Sequential and Parallel Timing

Suppose two dependencies take 200 ms and 300 ms respectively, ignoring overhead:

| Call pattern | Approximate completion time |
|---|---:|
| Sequential: call A then call B | 200 + 300 = 500 ms |
| Parallel: call A and B together, wait for both | max(200, 300) = 300 ms |

Actual benefit depends on task creation overhead, connection pools, CPU load, network, retries, and how the application awaits results. If one branch depends on the other's data, you cannot parallelize them merely by changing call APIs while keeping business logic intact.

### How to Read Sibling Spans

Spans sharing the same `parent_span_id` are child operations of the same parent span. If they overlap, it indicates concurrency or asynchronous activity. However, sibling spans do not necessarily execute fully in parallel: one span might launch a task and return early while the child task continues depending on instrumentation, or overlap may reflect multiple independent tasks within the same request.

Check:

- Do the spans share the same parent or only the same trace ID?
- Do their start/end intervals actually overlap?
- Does the parent span wait for all children to complete before ending?
- Do the operations have data dependencies or were they merely launched together?
- Are there span links or separate contexts representing async relationships rather than parent-child?

## Identifying the Critical Path

The critical path is the sequence of operations and waits that determines when a request can finish. In a sequential branch, many operations sit on the critical path. In parallel branches where the request waits for all of them, the last-finishing branch usually determines completion time. A span with a long duration that is not on the critical path may not add to response latency.

Example:

```text
checkout  SERVER  0 ms ----------------------------------------- 900 ms
  validate-cart       20 ms ---- 90 ms
  inventory           100 ms ----------- 300 ms
  payment             110 ms -------------------------------- 850 ms
    authorize         130 ms ----------------------------- 790 ms
    db-write          160 ms -- 250 ms
  publish-event                                             860 ms -- 880 ms
```

In this example, `payment` is the branch dominating the request. `db-write` only takes 90 ms and does not explain the entire 740 ms of the payment branch. You need to open the `authorize` span to see whether the remaining time was waiting on the provider, retries, internal processing, or an instrumentation gap. `publish-event` starts after payment and also sits near the end of the request.

A practical technique is to follow the last-finishing branch from the root span, then step into the last-finishing child span within that branch. Repeat until you reach an explainable operation or a time segment lacking detailed spans. Uninstrumented segments should be investigated via logs, metrics, or added instrumentation.

Not every UI automatically computes the critical path across all relationship types. Inspect the timeline and timestamps directly, especially when traces involve links, messaging, fan-out/fan-in, or clock skew.

## Distinguishing Types of Wait Gaps

A gap between spans is a signal to investigate, not a root-cause conclusion. Different types of waits require different corroborating signals.

| Sign | Possibility | Evidence to check |
|---|---|---|
| Gap before the first child span starts | Uninstrumented internal work, scheduler wait, or acquiring connection | App logs, profiling, thread pool and connection pool metrics |
| Client span much longer than corresponding server span | Network time, proxy, queue before server instrumentation, or client overhead | Client/server timestamps, gateway/proxy metrics, DNS/connect/TLS instrumentation |
| Producer finishes early, consumer span starts late | Message waiting in broker | Queue depth, oldest message age, enqueue/dequeue timestamps, and consumer lag |
| Span has multiple attempts or retry events | Backoff/retry when dependency fails or is slow | Retry count, retry delay, per-attempt status, and dependency logs |
| Database span starts late after app enters handler | Waiting for connection pool, lock, or scheduler before query | Pool wait metrics, database lock/wait metrics, and driver logs |
| Long gap between two sequential child spans | Uninstrumented code, semaphore/rate-limit wait, or business logic | Milestone logs, profiler, queue/thread metrics, and source code |
| Child spans finish while parent continues | Post-dependency work, response serialization, cleanup, or waiting on another branch | Sibling spans, logs, and instrumentation at the end of the handler |

### Network Wait vs. Dependency Processing Time

A `CLIENT` span typically covers the time from when the client initiates the call until it receives the result. The `SERVER` span on the dependency describes the time server instrumentation spent handling the request. A client span longer than the server span is a cue to investigate the difference, not an exact measurement of network latency.

The difference may include DNS, TCP/TLS handshake, proxies, request/response transmission, queueing ahead of server instrumentation, client-side serialization, or time after the server span ends. If finer separation is needed, add appropriate instrumentation and correlate network/proxy/client metrics.

### Waiting in a Message Broker

In asynchronous processing, the producer span may end when the message is published, while the consumer span starts only when a worker receives the message. The interval between them can represent queue delay. Traces can connect producer and consumer via propagated context or span links, depending on semantic conventions and the messaging model.

To verify queue delay:

1. Locate the producer span and record the publish timestamp.
2. Locate the associated consumer span and record when processing started.
3. Compare message timestamps, broker enqueue/dequeue timestamps, and consumer lag.
4. Check consumer concurrency, partition assignment, retries, and dead-letter queues.
5. Separate queue delay from processing time inside the consumer span.

If context is not propagated or traces are dropped by sampling/filtering, producer and consumer may not appear in the same trace. Do not conclude the broker lost messages just because Jaeger cannot link the two spans.

### Waiting Due to Retries and Backoff

Retries often make an operation take longer overall even when each individual call to the dependency is not unusually slow. One client span may encompass multiple attempts, or instrumentation may emit a separate span per attempt. Pause intervals between attempts may be recorded as events or appear simply as gaps on the timeline.

When spotting retries:

- Determine attempt count and duration per attempt.
- Check the status/error of each call.
- Check whether backoff is fixed or exponential, and whether jitter is present.
- Check whether retries sit on the request's critical path.
- Correlate retry rate with dependency error rate and increased load.

Retries can amplify load when a dependency is already overloaded. Do not simply raise timeouts or retry counts to address latency without checking dependency health.

## A Gap Does Not Equal Network Latency

Jaeger only displays spans that were created, exported, ingested, and stored. If code does not emit a span for a processing segment, the timeline will show a gap. That gap could be:

- Uninstrumented synchronous business logic.
- A thread waiting or a task queued for an executor slot.
- The application waiting on a connection pool, semaphore, lock, or rate limiter.
- Serialization/deserialization or response handling without a dedicated span.
- A span dropped by sampling or filtering.
- Lost context propagation causing subsequent operations to fall outside the trace.
- A span lost along the export/ingest/storage path.

To tell them apart, check log timestamps, queue/pool metrics, thread dumps, or profiling. If you need ongoing visibility into that segment, add custom spans or appropriate instrumentation rather than guessing from gaps.

## Reading the Timeline in Jaeger UI

When opening a trace in Jaeger UI, you can follow this sequence:

1. Identify the root span and total request duration.
2. Expand child spans and observe bars along the horizontal axis.
3. Compare start/end times to tell sequential spans from overlapping ones.
4. Group sibling spans by parent and inspect parallel branches.
5. Find the last-finishing branch to identify the potential critical path.
6. Drill into long spans to inspect child spans, attributes, events, status, and links.
7. Look for unspanned gaps and correlate logs/metrics to understand uninstrumented segments.
8. Compare against a successful or faster trace of the same operation.

When selecting traces for analysis, filter by the same service, operation, and incident time window. Pick multiple slow traces rather than one sample to avoid concluding from an anomaly. Compare both duration and structure: the same operation may follow different dependency branches depending on cache hits, feature flags, or input data.

## Example Analysis of a Request with Parallel Branches

Suppose `GET /product/{id}` performs three tasks:

- Fetch product info from catalog: 120 ms.
- Fetch price from pricing: 250 ms.
- Fetch recommendations from recommendation: 420 ms.

Catalog runs first because the product must be validated; afterward pricing and recommendation run in parallel. Approximate timings:

```text
product-api       0 ms ------------------------------------------ 600 ms
catalog           20 ms -------- 140 ms
pricing                              150 ms ---------------- 400 ms
recommendation                       155 ms --------------------------- 575 ms
```

If the request must wait for both pricing and recommendation, the recommendation branch is the slower one. You need to find why recommendation took 420 ms: child spans may point to a remote model service, cache, database, or internal processing.

If business requirements allow returning the response without waiting for recommendations, you could consider returning catalog/pricing results first and loading recommendations asynchronously. That is a product design and consistency decision, not merely a tracing change. The trace provides latency cost data for each branch so engineering and product teams can evaluate trade-offs.

## Example Analysis of a Request with Sequential Wait Gaps

Suppose a checkout trace shows:

```text
checkout             0 ms ----------------------------------------- 1000 ms
validate             20 ms --- 80 ms
reserve              350 ms -------- 520 ms
charge               700 ms -------------------------- 950 ms
```

The gaps from 80 to 350 ms and from 520 to 700 ms are not explained by child spans. You cannot immediately conclude they are network delays. Possibilities include:

- Uninstrumented conditional checks or internal computation.
- Request waiting on a connection pool before calling reserve.
- Application waiting on a lock or semaphore.
- An uninstrumented dependency call.
- A task submitted to an executor waiting for an available worker.

Add milestone logs or internal spans at key boundaries, then correlate with thread/connection pool metrics. If instrumentation reveals the 270 ms gap was pool wait time, the fix is completely different from the reserve dependency taking 270 ms over the network.

## Clock Skew and Timestamps Across Multiple Machines

Spans across different services receive timestamps on different machines. If system clocks drift, a child span may appear to start before its parent or show implausible timing relationships. This discrepancy is more noticeable when operations are short or spans sit close together.

When analyzing:

- Synchronize node/container host clocks using the platform's time mechanism.
- Do not infer causality from a difference of a few milliseconds if clocks are untrusted.
- Use parent-child relationships, trace context, and event timestamps alongside the timeline.
- Check the clock skew adjustment behavior of your Jaeger version if the UI provides it.
- For client/server spans, compare timestamps and durations while keeping in mind that two machines may have clock drift.

Clock skew does not always explain abnormal durations. A single span's duration is usually measured within the same process, whereas comparing absolute times across two processes is affected by separate clocks.

## Limitations of Inferring from Traces

A trace describes what instrumentation recorded and what the pipeline retained. A single trace does not necessarily capture every operation or every request:

- Sampling may drop entire traces or data before reaching Jaeger.
- Filter processors may drop spans and break parent-child relationships.
- Automatic instrumentation may not cover every library or code path.
- Context propagation can fail across thread pools, reactive frameworks, or message brokers.
- Storage retention may expire older traces.
- Parallel spans overlap and cannot have their durations summed like sequential steps.

When a span is missing, you cannot conclude the operation did not occur. Check sampling, instrumentation, exporters, Collector pipeline, and storage before drawing conclusions.

## Workflow for Investigating Latency with Traces

1. **Define scope:** select the service, operation, environment, and time range where metrics show increased latency.
2. **Select representative traces:** pick several slow traces, normal traces, and error traces of the same operation.
3. **Read the root span:** record total duration and safe request attributes.
4. **Classify relationships:** identify sequential spans, overlapping sibling spans, links, and async branches.
5. **Find the critical path:** trace the last-finishing dependency branch.
6. **Break down wait intervals:** inspect client/server pairs, queues, retries, connection pools, executors, and uninstrumented segments.
7. **Correlate other signals:** use logs by trace/span ID, dependency metrics, queue depth, pool utilization, and profiling.
8. **Verify hypotheses:** compare multiple traces, deployment versions, and configuration changes.
9. **Document evidence-backed findings:** state spans, intervals, dependencies, and confirming signals; separate observed facts from unverified hypotheses.

## Checklist for Reading Calls and Wait Gaps

- [ ] Identified root span and total request duration.
- [ ] Grouped spans by parent to recognize sibling spans.
- [ ] Distinguished sequential spans from overlapping spans.
- [ ] Avoided summing durations of parallel spans to compute wall-clock latency.
- [ ] Identified the potential critical path and last-finishing branch.
- [ ] Inspected client/server spans before concluding network latency.
- [ ] Checked producer/consumer spans and broker metrics when suspecting queue delay.
- [ ] Checked retries, backoff, connection pools, and executors when wait gaps appear.
- [ ] Avoided treating uninstrumented gaps as definite proof of a single wait type.
- [ ] Considered clock skew across processes.
- [ ] Correlated logs, metrics, or profiling and compared multiple traces.

## Key Takeaways

Sequential calls appear back-to-back on the timeline; parallel calls have overlapping spans. When a request waits on multiple parallel branches, the last-finishing branch usually governs latency. Do not sum durations of overlapping branches to compute overall request time.

Gaps between spans may be uninstrumented processing, executor/connection-pool/lock waits, queue delays, network/proxy overhead, or data dropped by sampling/filtering. Inspect client/server spans, producer/consumer pairs, retries, and dependency metrics to classify them. Traces help locate the critical path and isolate the region; logs, metrics, profiling, and code inspection confirm the cause.

## References

- [Jaeger – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): viewing traces, spans, and timelines in the Jaeger UI.
- [Jaeger – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): trace backend, ingest, and query model.
- [OpenTelemetry – Traces](https://opentelemetry.io/docs/concepts/signals/traces/): trace, span, parent-child, links, and span timing.
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): SpanContext, SpanKind, links, events, and span lifecycle.
- [OpenTelemetry Semantic Conventions – HTTP](https://opentelemetry.io/docs/specs/semconv/http/): client/server span attributes and relationships.
- [OpenTelemetry Semantic Conventions – Messaging](https://opentelemetry.io/docs/specs/semconv/messaging/): producer/consumer, context propagation, and links for messaging.
