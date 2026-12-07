# Reading Flame Graphs, Waterfalls, and Span Trees

When you open a trace in Datadog APM, you are viewing a single concrete execution of the system. The timing bars and span relationships help answer where the request went, which steps ran in parallel, and what needs further investigation.

Three complementary views:

- **Trace flame graph** helps visualize nested structure alongside time.
- **Waterfall** helps compare start times, end times, and overlaps.
- **Span tree** helps read parent-child relationships without confusing display order for causality.

This lesson uses a hypothetical checkout trace for practice. The IDs, durations, services, and timeline below are illustrative data, not a trace collected from Datadog.

## 1. Start with the trace's scope

Before looking for the widest bar, read the contextual details:

```text
What environment is this?
What are the service and resource of the entry operation?
Which application version is this?
When did the trace start?
What was the request outcome?
What signs of missing data are present?
```

A trace is a collection of spans describing related operations. A service identifies an application component; a resource typically represents an endpoint, query, or job. [APM Terms and Concepts documentation](https://docs.datadoghq.com/tracing/glossary/)

Do not treat every trace sharing the same service name as the same kind of request. `GET /health`, `POST /checkout`, and a background job have different targets, loads, and normal durations.

### One trace does not represent the entire system

Trace Explorer has search scopes for ingested data and indexed/retained data. Collection and retention policies affect which traces are available to inspect. [Trace Explorer documentation](https://docs.datadoghq.com/tracing/trace_explorer/)

A very slow trace shows that one slow case exists in the observed data. To know how common it is, check more traces, distributions, or corresponding metrics.

Conversely, a fast trace does not prove the service has no errors.

## 2. Read a span as a timed operation

| Field | Question answered |
|---|---|
| Trace ID | Which trace does the span belong to? |
| Span ID | Which specific operation? |
| Parent ID | Which operation is the direct parent? |
| Service | Which component emitted the span per configuration? |
| Operation name | What kind of work is being measured? |
| Resource | Which endpoint, query, or task? |
| Start time | When did the operation start? |
| Duration | How long the operation remained open |
| Error/status/tags | What outcome and context were recorded? |

Formula:

```text
End = Start + Duration
```

Duration typically includes wait time inside the instrumented operation. It is not by default CPU time, pure computation time, or processing time on an external server.

For example, a 300 ms HTTP client span can include connection, sending, waiting, and reading the response depending on how the library is instrumented. Check the span type and integration before interpreting.

### Parent ID differs from row order

If span C appears below span B, that does not prove B called C.

Parent-child relationships must be based on tracing structure. The timeline shows temporal relationships; the tree shows recorded parent relationships. Both types of information must be read together.

## 3. Sample trace with two parallel branches

Assume a synchronous request starts at 0 ms and completes at 500 ms.

The application validates input, launches inventory and payment in parallel, waits for both, serializes the response, and finishes the request. This is the known behavior of the example, not something inferred solely from bar positions.

| ID | Parent | Service | Operation/resource | Start | End | Duration |
|---|---|---|---|---:|---:|---:|
| A | — | checkout-api | POST /checkout | 0 | 500 | 500 ms |
| B | A | checkout-api | validate | 10 | 40 | 30 ms |
| C | A | inventory | reserve | 40 | 240 | 200 ms |
| D | A | payment | authorize | 40 | 390 | 350 ms |
| E | D | payment | HTTP gateway call | 60 | 370 | 310 ms |
| F | A | checkout-api | serialize_response | 390 | 450 | 60 ms |

Span tree:

```text
A checkout-api: POST /checkout [0, 500]
├── B checkout-api: validate [10, 40]
├── C inventory: reserve [40, 240]
├── D payment: authorize [40, 390]
│   └── E payment: HTTP gateway call [60, 370]
└── F checkout-api: serialize_response [390, 450]
```

All marks are in milliseconds from when A started.

What can be determined:

- C and D are both direct children of A.
- E is a child of D.
- C and D overlap in time.
- F starts when D finishes.
- A encompasses the remaining spans in the sample trace.

## 4. Reading the trace flame graph

In Trace View, the flame graph places spans on a timeline, showing nesting relationships and colors according to the chosen grouping. [Trace View documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/)

Sequential reading method:

1. Look at the time axis and the full range being viewed.
2. Identify the entry operation.
3. Follow the layers to see parents and children.
4. Find branches with long durations or many repeated spans.
5. Select a span to read its details.
6. Cross-check the waterfall when you need to distinguish overlaps.

A is widest because it encompasses the request. Being 500 ms wide does not indicate which code used 500 ms of CPU.

D and E cover nearly the same portion of time. E is not a separate 310 ms interval to add on top of D's 350 ms; it sits inside D.

### Read colors according to the legend

If colored by service, two spans sharing a color may simply belong to the same service. A different color also does not automatically indicate an error.

When looking for errors, use error status and details, not just bar color. Depth also does not rank severity: a deep branch can come from many wrappers, while a shallow branch can still contain a very slow call.

### Distinguish from CPU profiles

In trace view, the horizontal axis represents the span timeline. CPU profiling can use flame graphs to represent CPU samples by call stack, with a different meaning. [Profile Visualizations documentation](https://docs.datadoghq.com/profiler/profile_visualizations/)

Before saying "this bar is wide", determine whether you are viewing a trace or a profile and what quantity the horizontal axis represents.

## 5. Using the waterfall to read order and overlap

The waterfall displays each span as a row with its time range and operation details. It is useful when focusing on specific spans and comparing timestamps. [Trace View: Waterfall documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/#trace-visualizations)

For the sample trace:

| Phase | Present spans | Reading |
|---|---|---|
| 0–10 | A | No child span in the sample data |
| 10–40 | A, B | Validation |
| 40–60 | A, C, D | Inventory and payment start in parallel |
| 60–240 | A, C, D, E | Inventory overlaps with gateway call |
| 240–370 | A, D, E | Inventory finished, payment still open |
| 370–390 | A, D | Payment completes remaining work |
| 390–450 | A, F | Serialize response |
| 450–500 | A | Final portion has no child span |

Two horizontally overlapping bars mean the open span intervals overlap. That does not prove two CPU cores executed continuously during that interval. One operation may wait on I/O while the other is active.

### Starting earlier does not mean finishing earlier

C and D both start at 40 ms:

```text
C finishes: 240 ms
D finishes: 390 ms
```

D can determine when the join completes in the given behavior. Reading only start order makes it easy to miss this difference.

### Same duration, different impact

Two sequential calls:

```text
X: 0–200 ms
Y: 200–400 ms
```

differ from two parallel calls:

```text
X: 0–200 ms
Y: 0–200 ms
```

Both have a total duration sum of 400 ms. The covered timeline span is 400 ms in the first case and 200 ms in the second.

## 6. Do not sum all spans into request latency

Sum of durations in the example:

```text
A + B + C + D + E + F
= 500 + 30 + 200 + 350 + 310 + 60
= 1450 ms
```

The request finished in 500 ms.

Two reasons the sum is larger:

1. Parent spans include the time of child spans.
2. Parallel branches overlap.

Both cause double-counting if summed directly.

### Client spans and server spans

A call to another service may show both a client span and a server span. They measure two sides of a single interaction, not two independent latency additions.

Ask:

```text
From where to where does the client measure?
From where to where does the server measure?
How do the timestamps overlap?
Is there connection, queue, or network time outside the server span?
```

Do not add client duration and server duration together and call that total request time.

### Root duration vs. end-to-end duration

In the synchronous example, A starts earliest and finishes latest, so A's duration equals the end-to-end interval of the sample.

Do not apply this by default to all traces. Background operations can continue after the initiating span, and observed data can also be partially missing. Cross-check headers, timestamps, and the operation model before using one value as user-perceived latency.

## 7. Understanding parts without child spans

In A:

```text
0–10 ms: 10 ms
450–500 ms: 50 ms
Total portion not covered by direct children: 60 ms
```

The calculation uses the **union of intervals** of the children.

Direct children:

```text
B: [10, 40]
C: [40, 240]
D: [40, 390]
F: [390, 450]
```

The union is:

```text
[10, 450] → 440 ms
500 - 440 = 60 ms
```

C lies within the portion already covered in time by D, so it does not add another 200 ms to the union.

Wrong calculation:

```text
500 - (30 + 200 + 350 + 60) = -140 ms
```

The negative result shows overlapping portions were subtracted twice.

### Remaining time is not yet CPU time

The 60 ms can include application work without child spans, lock waiting, scheduling, middleware, uninstrumented I/O, or missing span data.

Logs, runtime metrics, profiling, or suitable instrumentation are needed to tell them apart.

### Datadog's Exec Time has its own rules

Datadog defines execution time by the portion of a span considered active and allocates overlapping time when children run concurrently. Do not assume the Exec Time column equals a hand-written "duration minus sum of children" formula. [Datadog Glossary: execution time](https://docs.datadoghq.com/glossary/#execution-time)

The 60 ms calculation only explains the portion of A's timeline not covered by direct children. It does not replace the definitions or allocation rules of every UI column.

## 8. Prioritize branches that affect completion time

In the example, the application waits for both inventory and payment before serializing.

```text
Inventory finishes: 240 ms
Payment finishes: 390 ms
Join completes: 390 ms
```

Payment is the branch to inspect first if the goal is to reduce the completion time of the join segment.

### Optimizing inventory may not reduce request duration

Reducing C from 200 down to 100 ms, still starting at 40 ms:

```text
New inventory finish: 140 ms
Payment still finishes: 390 ms
```

The join still waits for payment. Assuming no other interactions, the request is not faster yet.

Faster inventory may save resources or help other cases, but it does not automatically reduce latency for this request.

### Reducing the gateway call in the model

If E is reduced by 100 ms and other parts remain unchanged:

```text
D finishes at 290 ms instead of 390 ms
C still finishes at 240 ms
F starts at 290 ms and lasts 60 ms
Final portion of A stays 50 ms
A can finish at 400 ms
```

Reduction:

```text
500 - 400 = 100 ms
100 / 500 = 20%
```

This is a hypothetical model, not an optimization guarantee. Changes can expose another bottleneck or affect concurrency.

### The tree does not show every wait condition

Two spans sharing a parent do not prove the parent must wait for both. You must understand the code, framework, or logs.

A task can be triggered without participating in the request's completion condition. Before claiming which branch determines latency, verify the await, join, and operation completion logic.

## 9. Follow the tree to define investigation scope

In D:

```text
D payment authorize: 40–390 ms
└── E HTTP gateway call: 60–370 ms
```

There are 20 ms before E and 20 ms after E.

Grounded note:

> Most of authorize's duration overlaps with the instrumented gateway call.

Unsupported conclusion:

> Payment used 350 ms of CPU.

Or:

> The gateway server definitely processed for 310 ms.

E is a client span. It can include time outside server processing; gateway-side data or client details are needed to break it down further.

### Read the right span's metadata

When selecting E, check:

```text
Service and resource
Operation type
Peer or call target if present
HTTP status or error
Timeout information
Retry attempt if present
Environment and version
```

Do not infer from the name "gateway" that the other side is fully instrumented. You may only be seeing the dependency from the client side.

Resource is a convention-based label and does not necessarily contain all request parameters or the full query.

## 10. Read errors alongside request outcomes

An error span indicates an operation recorded an error. It does not prove the overall request ultimately failed.

Example:

```text
checkout.process
├── payment attempt 1: timeout, error
├── payment attempt 2: success
└── serialize_response: success
```

The root may succeed after a retry while users still suffer increased latency.

| Question | Evidence |
|---|---|
| Which operation failed? | Span error and details |
| Was the error handled? | Subsequent spans, root status, logs, and code |
| Were there retries? | Attempts and timestamps |
| How did the error increase latency? | Timeline and dependencies |
| Is this pattern common? | Multiple traces or aggregated data |

Do not treat the first error on screen as the first cause in time or causality.

### Shape can suggest timeouts

Multiple repeated client calls with durations near the same threshold can suggest a configured timeout. This is a hypothesis to verify.

Cross-check durations across attempts, error types/messages, timeout configuration, logs, and dependency state. One 1,000 ms trace is not enough to prove a timeout is set to 1 second.

## 11. Many short spans can also cause slowness

Example:

```text
20 sequential database calls
15 ms per call
Total sequential call portion ≈ 300 ms
```

If you only look for spans over 100 ms, you will miss this pattern.

Check:

- Are the calls to the same resource or different ones?
- Sequential or parallel?
- Does the count scale with item count?
- Are they repeating the same data?
- Is there an initial call followed by many dependent calls?

Identical queries do not automatically prove N+1, but they provide a reasonable investigation lead when checked against code and inputs.

### Use Span List to select groups

Span List helps group resources and inspect counts, durations, and timing values. It is helpful when a trace has too many spans to read bar by bar. [Trace View documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/)

Select a group of interest, then return to the waterfall to understand ordering and overlap.

Most spans does not equal largest latency impact. A group of many short parallel operations differs from a sequential group.

## 12. Gaps and missing spans

A trace without a database span does not prove the application did not call the database.

Possibilities:

| Possibility | Where to check |
|---|---|
| Uninstrumented library or version | Compatibility and integration |
| SDK loaded at the wrong time | Entrypoint and startup |
| Context not crossing tasks/queues | Propagation |
| Component failed to emit or data not retained | Sending errors and data policies |
| UI filtering | Query and display state |
| Operation belongs to another trace | Context or span links |

Start by confirming the operation occurred via code paths or logs, then inspect the corresponding instrumentation layer.

### Unusual time relationships

Timestamps that mismatch expectations can relate to async tasks, bad context, host clocks, incorrect span start/finish calls, or missing data.

Do not manually edit durations to make the tree look sensible. Verify instrumentation and the execution model first.

### Span links differ from regular children

Queues or batches may use links for relationships outside the parent-child tree. Datadog supports links within the same trace or across traces. [Span Links documentation](https://docs.datadoghq.com/tracing/trace_collection/span_links/)

If a consumer is in another trace by design, inspect links and related IDs rather than concluding the consumer vanished.

## 13. Compare appropriate traces

Hold steady or clearly note:

```text
Service and endpoint
Environment
Version
Request type and input characteristics
Success/error outcome
Region or instance when relevant
Load phase
```

Standalone hypothetical table for practicing comparison:

| Component | Baseline trace | Slow trace | Question |
|---|---:|---:|---|
| Root | 200 ms | 500 ms | Where is the increase? |
| Gateway call count | 1 | 1 | No increase in attempts in sample |
| Gateway client call | 80 ms | 310 ms | Why did the call lengthen? |
| Database call count | 2 | 2 | Check duration of each call |
| Serialize | 50 ms | 60 ms | Increased, but does not explain the whole gap |
| Error | No | No | Slow does not necessarily mean error |

Do not require durations to sum to the root. A slow trace with the same shape and wider dependency bars suggests a different mechanism than a trace with 50 extra queries.

### Do not sum percentiles of spans

The p95 of database, payment, and serialize can belong to different requests. Summing them does not produce the p95 of the total request.

Read traces to understand timing relationships; use proper aggregations to evaluate distributions and prevalence.

One flame graph explains one sample, not service-wide statistics.

## 14. Process for reading a trace

1. Confirm service, resource, env, version, and time.
2. Read the request outcome and signs of missing data.
3. Look at the overall shape, long branches, and repeated groups.
4. Select the branch needing explanation rather than just the root.
5. Use the waterfall to read start/end, sequentiality, and overlap.
6. Follow parent-child to verify structure.
7. Open metadata and errors on relevant spans.
8. Cross-reference logs and runtime within the appropriate scope.
9. Compare against other traces.
10. Write hypotheses and next verification steps.

Note for the sample trace:

> The checkout request completed in 500 ms. Inventory and payment overlap; the application waits for both before serializing. Payment finishes later. Inside payment, the gateway client span lasts 310 ms out of 350 ms total. Logs and dependency-side data are needed to explain the wait portion.

This observation chooses an investigation direction without attributing cause to an external system solely from a bar label.

An unsupported claim:

> Payment consumed 350 ms of CPU so CPU needs to be increased.

The sample trace does not measure CPU. Resource and workload data are needed before choosing that action.

## 15. Practice exercises on the sample trace

### A — Total duration

Why is the sum of the six spans 1,450 ms while the request is 500 ms?

Because parent-child relationships and parallel branches cause time to be counted multiple times. Durations do not form non-overlapping segments.

### B — Portion of A not covered by direct children

```text
Union of children: [10, 450] = 440 ms
Remaining portion: 500 - 440 = 60 ms
```

We cannot yet attribute the 60 ms to CPU or a specific cause.

### C — Optimizing inventory

Does reducing C by 100 ms automatically reduce the request by 100 ms?

Not under the given behavior: payment still finishes at 390 ms and the join still waits for it.

### D — Gateway call

E is a 310 ms client span. Can we say the gateway server processed for exactly 310 ms?

Not yet. A client span can include time outside server processing.

### E — Handled error

First attempt failed, second attempt succeeded, root returned success. What needs inspection?

The cause of the failed attempt, retry behavior, and latency impact. A successful root does not erase the significance of the earlier error.

### F — Many small calls

Two traces each have 30 calls of 10 ms; one is sequential, the other nearly completely overlapping. Why is the impact different?

Sequential time adds up, while parallel time overlaps. Start/end timestamps and wait conditions are needed to determine completion time.

## 16. Self-check and handoff

1. How does the horizontal axis of a trace flame graph differ from a CPU profile?
2. Does span color represent service or error?
3. What does Parent ID tell you that row order does not?
4. Why isn't the widest root the best optimization target?
5. Why should you not sum client and server durations?
6. When children run in parallel, how should interval union be used?
7. How does Exec Time differ from simple child subtraction?
8. Why isn't an unspanned interval automatically CPU time?
9. What logic is needed to tell which branch determines latency?
10. When does an error not equal a failed request?
11. What does a missing database span prove?
12. How can span links connect workflows across multiple traces?

An investigation record should include:

```text
Trace ID or permalink
Service, resource, env, version
Timestamp and time range
Operations inspected
Key start/end/duration values
Sequential, parallel, or async relationships
Errors and retry counts
Hypotheses
Missing evidence
Next verification steps
```

You have mastered this topic when you can read a trace by structure and timeline, explain overlapping time, and choose investigation paths without turning duration into an unsubstantiated causal conclusion.
