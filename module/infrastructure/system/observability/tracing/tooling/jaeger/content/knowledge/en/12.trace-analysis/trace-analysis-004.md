# Comparing Total Trace Duration with Individual Span Durations

When analyzing traces in Jaeger v2, the summary duration figure does not answer every performance question. A trace describes the full journey of a distributed request; each span describes the time of one specific operation within that journey. Spans can run sequentially, nested, or in parallel. Therefore, total trace duration, root span duration, the longest span duration, and the sum of all span durations are distinct quantities.

Comparing these quantities properly helps determine whether a request is slow due to a single dependency, many sequential operations, waiting between steps, or asynchronous work continuing after the parent span finishes. This article explains how to read the timeline, calculate intervals, identify overlaps and the critical path, and use discrepancies to isolate causes in Jaeger.

## 1. Three Types of Duration to Distinguish

### Duration of a Single Span

Each span has a start time and an end time. A span's duration is the difference between these two timestamps:

\[
\text{Span duration} = \text{end time} - \text{start time}
\]

For example, a span starting at 10:00:00.100 and ending at 10:00:00.180 has a duration of 80 ms. This duration covers the time during which the operation represented by the span was active, including I/O or dependency wait time if instrumentation wraps that operation. It is not necessarily CPU time.

### Time Envelope Covering the Entire Trace

To analyze the full span dataset currently available, you can compute the trace time envelope from the earliest start time to the latest end time:

\[
\text{Trace envelope} =
\max(\text{end time of spans}) -
\min(\text{start time of spans})
\]

This metric describes the wall-clock time spanning all observed spans in the trace. It can be larger than the root span duration if an asynchronous span ends after the root, or if the root span is missing from the data. If the root span is present, the envelope of the entire trace cannot be shorter than the root span's interval because the root is also part of the span set.

The Jaeger UI displays trace duration according to the UI version's presentation and queried data. When precise comparisons are needed, inspect the start/end times of spans in the trace rather than assuming the Duration label always equals root span duration. Clearly distinguish the UI-displayed value from the envelope calculation your team uses in reports.

### Sum of All Span Durations

The total span duration is the sum of each individual span's duration:

\[
\text{Sum of span durations} = \sum_{i=1}^{n}\text{duration}(span_i)
\]

This is the total operation time recorded across spans. When multiple spans run in parallel or are nested, intervals overlap and get summed multiple times. Consequently, the sum of durations can be much larger than the wall-clock time of the overall trace. Do not treat the sum of span durations as the time the user waited for the request to complete.

## 2. Root Span, Child Spans, and Total Trace Duration

The root span usually represents the top-level operation recorded by instrumentation, such as an incoming HTTP request to a service. Child spans describe internal work such as calling another service, querying a database, reading cache, or publishing a message.

Example:

~~~text
checkout-api  SERVER  POST /checkout  [0 ms ---------------- 100 ms]
  ├─ auth-service  CLIENT               [5 ms -- 20 ms]
  ├─ inventory     CLIENT               [20 ms -------- 75 ms]
  └─ payment       CLIENT                [30 ms ----------- 90 ms]
       └─ database CLIENT                  [40 ms -- 55 ms]
~~~

In this example, the root span lasts 100 ms. The child spans have durations of 15 ms, 55 ms, 60 ms, and 15 ms. The sum of the five span durations is 245 ms, yet the trace's wall-clock span is only 100 ms because child operations overlap inside the request.

Root span duration is useful for evaluating operation time at the service boundary. Child spans help explain where that time was spent. However, the root span does not necessarily enclose all asynchronous work launched by the request. If a background task continues after the root finishes, the trace envelope will be longer than the root span duration.

Not every trace in observed data contains a root span. The originating span may have been dropped by sampling or filtering, instrumentation may start mid-flow, or data may arrive from an uninstrumented upstream system. In such cases, do not call the earliest-starting span the root unless parent relationships confirm it.

## 3. Why Can Total Duration Exceed Trace Duration?

In a distributed request, multiple dependencies are often called concurrently. For example, the checkout service calls inventory and promotion in parallel. The user only has to wait until the required branch finishes, while each span still records its own full duration.

~~~text
Time (ms)       0       20       40       60       80      100
                |--------|--------|--------|--------|--------|
Root request    [--------------------------------------------]
Inventory           [------------------------]
Promotion              [------------------------------]
Risk check       [-------------]
~~~

If inventory takes 60 ms, promotion takes 70 ms, and risk check takes 25 ms, total child operation time is 155 ms. If all three run in parallel and the root ends when the last branch finishes, the request wait time might be roughly 70 ms plus overhead, not 155 ms.

Conversely, if operations run sequentially, total time on the execution path can be close to the sum of their durations:

~~~text
Root request    [--------------------------------------------]
Validate        [------]
Inventory              [------------]
Payment                            [----------------]
Persist                                              [------]
~~~

During analysis, inspect the timeline and dependency relationships instead of mechanically adding durations. The same sum of span durations can correspond either to a fast request thanks to parallelism or a slow request due to sequential execution.

## 4. Calculation Example from a Trace

Suppose a trace has the following spans. Times are expressed relative to the root span start:

| Span | Start (ms) | End (ms) | Duration (ms) |
|---|---:|---:|---:|
| checkout (root) | 0 | 100 | 100 |
| auth call | 5 | 20 | 15 |
| inventory call | 20 | 75 | 55 |
| payment call | 30 | 90 | 60 |
| database query | 40 | 55 | 15 |

From this table:

- Root span duration: 100 ms.
- Trace envelope: 100 - 0 = 100 ms.
- Longest span: payment call, 60 ms.
- Sum of all span durations: 100 + 15 + 55 + 60 + 15 = 245 ms.
- Sum of child span durations: 145 ms.

The 245 ms result does not mean the request took 245 ms. The child spans executed within the 100 ms root interval with substantial overlap. That figure represents total recorded span work, not elapsed wall-clock time.

### Parent Exclusive / Self Time

To estimate the time within a parent not covered by its direct child spans, subtract the **union of the child time intervals** inside the parent from the parent's duration. Do not subtract individual child durations one by one because children can overlap.

In the example, direct children cover:

- auth: 5–20 ms.
- inventory: 20–75 ms.
- payment: 30–90 ms.

The union of these intervals is 5–90 ms, which has a length of 85 ms. Checkout's estimated self time is 100 - 85 = 15 ms. The 40–55 ms database interval sits inside payment, so it is not subtracted a second time from the checkout parent.

This calculation is only useful when parent-child relationships and timestamps are trustworthy and the observed child spans are reasonably complete. If spans are dropped by sampling, filtered, or lack instrumentation, self time may include actual time spent on unrecorded work.

## 5. Reading the Timeline in Jaeger UI

When opening a trace in the Jaeger UI, inspect the overview first and then examine individual spans:

1. Record the trace ID, service, and operation of the trace.
2. Record the trace duration displayed by the UI and the start timestamp.
3. Identify the root span based on parent relationships, not by name alone.
4. Read the durations of the root span and the longest span.
5. Observe the start/end positions of each span on the timeline.
6. Look for overlapping intervals, gaps, and spans finishing after the parent.
7. Open span details to view kind, status, attributes, events, and links.
8. Cross-check timestamps with logs or metrics if needed.

The timeline normally renders span positions relative to the trace start time. Long bars indicate duration; horizontal position indicates start time. Bars sharing horizontal intervals may run concurrently. A child span starting after its parent and ending before its parent is the typical structure for a synchronous call.

Service and operation names help identify which layer performed the work. Span kind also provides context: SERVER usually represents handling a request on the receiving side; CLIENT usually represents calling out to a dependency. A long CLIENT span can include network wait, server processing, and response wait, not just client CPU time.

## 6. Finding Bottlenecks from Duration Differences

Do not pick the span with the largest duration and conclude it is the bottleneck. You must check which dependency path the span lies on, whether it overlaps with other branches, and whether it is on the critical path.

| Observation | Initial interpretation | Next check |
|---|---|---|
| One child span nearly equals root duration | That operation may dominate request time | Check dependency latency, retries, and the corresponding server span |
| Multiple long child spans overlap heavily | Likely parallel fan-out | Identify the branch finishing last and the dependency actually blocking the response |
| Child spans follow one another sequentially | Likely a sequential dependency chain | Sum time along the dependency path and check wait steps between them |
| Root is long while child spans are short | Uninstrumented time or parent self-processing/waiting | Check business code, queues, locks, CPU, and instrumentation coverage |
| Trace envelope exceeds root | A span started earlier or ended later than root | Check async work, span links, missing root, and clock skew |
| Sum of durations far exceeds trace envelope | Overlaps or nested spans exist | Do not use sum of durations as user latency |
| Gaps exist between spans | Possible wait time or missing spans | Check instrumentation, queues, propagation, and sampling |

### Critical Path

The critical path is the dependency path that determines the completion time of a job. In a trace with multiple parallel branches, the branch finishing last usually governs completion time if all branches must finish before returning the response. Not every long span lies on the critical path: a branch may run in parallel and finish earlier than another branch.

To find the critical path:

- Reconstruct dependency relationships from parent-child links, span links, and business flow.
- Identify which operations must finish before the next operation starts.
- For parallel branches, determine the last-finishing branch that the parent waits for.
- Check retries, timeouts, and queueing on that branch.
- Confirm whether the application actually waits on that span before completing the request.

A trace only reflects relationships recorded by instrumentation. If code uses callbacks or message queues without propagating context, the span graph may not capture full dependencies. In that case, combine logs, metrics, and knowledge of application flow.

## 7. Distinguishing Processing Time, Wait Time, and CPU Time

Span duration is wall-clock time from start to end. It can encompass several components:

- CPU execution time.
- Network or database wait time.
- Connection pool or thread pool wait time.
- Lock, semaphore, or rate limiter wait time.
- Retry or backoff time if the span wraps the entire operation.
- Waiting for a response from another service.

Thus, a 500 ms span does not mean the application consumed 500 ms of CPU. To understand the cause, examine span attributes and events, the corresponding CLIENT/SERVER span on the peer service, and system metrics such as CPU, thread pool, connection pool, or database latency.

For example, a CLIENT span calling a database takes 400 ms, while the database server span takes only 40 ms. The difference could be network, queueing ahead of database instrumentation, pool acquisition, serialization, or response return time. If instrumentation emits separate spans for connection acquisition and query execution, the timeline will help decompose those components.

Do not accurately infer CPU time from trace duration. Use a profiler or CPU metrics to measure CPU time.

## 8. Asynchronous Spans Extending Beyond the Root Span

A request can spawn background work and return a response before the background work finishes. For instance, checkout returns an HTTP response after saving the order, while event publishing or email sending continues asynchronously.

~~~text
checkout root       [0 ms -------------------- 80 ms]
persist order          [10 ms ------ 40 ms]
publish event            [20 ms ------------------------------- 140 ms]
send notification                            [70 ms ----------- 125 ms]
~~~

In this example, the root span finishes at 80 ms, while publish event finishes at 140 ms. The trace envelope is 140 ms if all spans belong to the same trace and are stored. This is not necessarily a bug: the root describes response latency, whereas async spans describe work continuing afterward.

To represent background work relationships, you can use span links where appropriate in the OpenTelemetry model instead of creating semantically incorrect parent-child links. A link expresses a relationship between spans/traces without claiming one span is a direct child of the other.

When comparing trace duration and root duration, ask what you are measuring:

- Time the user waited for the response: typically inspect the server/root span at the request boundary.
- Time until all related work completes: inspect the trace envelope or background spans.
- Time of a single dependency: inspect the corresponding CLIENT/SERVER span.
- Internal service processing time: inspect the root span and intervals not covered by child spans, keeping instrumentation completeness in mind.

## 9. Clock Skew and Inconsistent Timestamps

Spans from different services are generated on different machines. If clocks drift, the timeline may show a child starting before its parent or ending after an implausible offset. When calculating the trace envelope, a bad timestamp can inflate total trace duration or invert step order.

Signs to watch for:

- A child span has a start time noticeably earlier than its parent even though the code flow cannot execute that way.
- A span has a negative or extraordinarily large duration.
- The trace envelope is much larger than the request time logged by the service.
- Spans on a specific node share a similar offset.
- Trace timestamps differ from logs by a fixed offset.

Check NTP/time synchronization on hosts and nodes, application timezones, how timestamps are generated, and log precision. OTLP timestamps represent absolute points in time; timezone mainly affects display, whereas clock skew affects recorded values. Do not manually add/subtract offsets to spans to make the timeline look right before finding the source of drift.

## 10. Missing Spans Distort Comparisons

A trace may be incomplete because:

- Head sampling dropped the trace in the SDK.
- Tail sampling dropped the trace or received incomplete spans before the decision deadline.
- A filter processor dropped certain spans.
- The exporter queue overflowed or requests were rejected.
- Context propagation broke between services or across a message broker.
- A service was not instrumented.
- Storage retention or indexing made part of the data no longer queryable.

If child spans are missing, gaps inside the root may be mistaken for internal processing time. If the root is missing, the trace envelope only covers the remaining spans. If spans on a slow branch are missing, the critical path inferred from the trace may be wrong.

Before comparing durations, confirm the trace contains the expected services/spans. Cross-check span count, service names, parent span IDs, links, status, and exporter/processor metrics. A trace that looks short does not necessarily mean a fast request; slow data may have been sampled out or lost.

## 11. Workflow for Analyzing a Slow Trace

Follow these steps in order:

1. Locate the trace by service, operation, time range, or trace ID.
2. Record the trace duration shown by the UI and the span timestamps.
3. Identify the root span and record its duration separately.
4. List key child spans: service, operation, kind, start, end, duration, and status.
5. Identify the longest span and overlapping spans.
6. Distinguish sequential operation chains from parallel branches.
7. Identify the last branch the request waited on; verify the critical path.
8. Compare CLIENT spans with corresponding SERVER spans to separate network/queue time from server processing.
9. Check the parent's self time using the union of direct child intervals, avoiding double subtraction of overlaps.
10. Check for async spans ending after root, clock skew, and missing data.
11. Correlate with logs, metrics, or a profiler before concluding the cause.
12. Record the trace ID, durations, and bottleneck hypothesis in the incident notes.

An analysis worksheet you can use:

| Field | Value to record |
|---|---|
| Trace ID | ID of the trace being analyzed |
| Root service/operation | Root operation if present |
| Trace envelope | Max end - min start across observed spans |
| Root duration | End - start of the root span |
| Longest span | Span with the largest duration |
| Sum span durations | Sum of span durations, which may double-count overlaps |
| Critical path | Dependency chain governing completion time |
| Async spans | Related spans ending after root |
| Missing data | Expected services/spans that are absent |
| Clock confidence | Assessment of clocks and timestamps |

## 12. Diagnostic Example: Slow Root but Short Dependencies

Suppose the root span of `POST /checkout` lasts 900 ms. Observed child spans:

| Span | Duration |
|---|---:|
| Validate request | 25 ms |
| Inventory call | 110 ms |
| Payment call | 180 ms |
| Database write | 45 ms |

The sum of child span durations is 360 ms, much lower than the 900 ms root. Do not conclude that internal processing took exactly 540 ms simply by subtraction. Inspect the timeline to see whether child spans overlap, whether there are wait gaps before calling dependencies, and whether instrumentation omitted any operations.

Possible causes:

- The request waited on a thread pool or connection pool before a child span was created.
- Code performed uninstrumented internal work.
- Retries or backoffs occurred without separate spans.
- A dependency call is missing due to context propagation or sampling.
- The root span includes response serialization or waiting on a background task.

Check logs by trace ID, thread pool metrics, connection pool metrics, and code paths before choosing an optimization.

## 13. Diagnostic Example: High Total Span Duration Yet Fast Request

Suppose the root span lasts 120 ms and has four child spans running in parallel, each taking 80–100 ms. The sum of durations across root and child spans can exceed 400 ms, yet the request only took 120 ms because the branches ran concurrently.

In this case, optimizing the longest branch can reduce latency if that branch is on the critical path. Optimizing a shorter branch that already finishes earlier may reduce total work without changing response time. If the goal is reducing backend cost or resource usage, total span duration still matters; if the goal is reducing user latency, focus on the critical path.

## 14. Common Misinterpretations

| Misconception | Why it is wrong | Correct reading |
|---|---|---|
| Sum of span durations is request time | Spans can run in parallel and be nested | Use root duration or trace envelope per measurement goal |
| Longest span is always the bottleneck | The span may lie off the critical path | Check dependencies and what the parent actually waits on |
| Root duration always equals trace duration | Async spans can end after root; root can also be missing | Compare timestamps across all spans and root separately |
| Parent duration minus sum of child durations is self time | Child overlaps cause time to be subtracted multiple times | Subtract the union of direct child intervals intersecting parent |
| Duration is CPU time | Duration includes network, queue, and I/O wait | Use a profiler/CPU metrics to measure CPU |
| A short trace proves a fast request | Spans may be missing or sampled | Verify trace completeness and sampling |
| Out-of-order timeline proves an app bug | Clock skew can shift timestamps | Check clocks and propagation first |

## 15. Pre-Conclusion Bottleneck Checklist

- Confirmed exact trace ID and time range.
- Distinguished trace envelope, root duration, and sum of span durations.
- Identified root span via parent relationships.
- Inspected the timeline to spot overlaps and sequential operations.
- Checked whether the longest span actually lies on the critical path.
- Distinguished dependency CLIENT spans from SERVER spans.
- Checked async spans ending after root.
- Calculated self time using the union of child intervals, not naive subtraction of durations.
- Verified sampling, filtering, and trace completeness.
- Checked clock skew and timestamp accuracy.
- Correlated with logs, metrics, or a profiler before proposing optimizations.

## 16. Conclusion

Total trace duration, root span duration, and the sum of individual span durations answer different questions. Trace envelope describes the wall-clock interval spanning observed spans; root span typically reflects the operation at the request boundary; sum of span durations reflects total recorded operation time and may double-count parallel or nested work.

When analyzing Jaeger traces, combine summary numbers with the timeline and span relationships. Identify overlaps, sequential chains, critical path, self time, asynchronous work, and potential missing data before declaring a bottleneck. Correlate traces with logs, metrics, and profilers to move from duration observations to actionable root causes.
