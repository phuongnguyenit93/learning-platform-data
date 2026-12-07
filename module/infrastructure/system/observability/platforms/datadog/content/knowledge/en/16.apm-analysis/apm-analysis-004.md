# Distinguishing Span Time, Wait Time, and Self Time

A one-second span does not mean the CPU ran that code for a full second. The operation could be waiting for a connection, waiting on a downstream dependency, waiting on a lock, or paused by runtime mechanisms. Conversely, what is called self time in a trace view is not automatically CPU time either.

To read APM accurately, you must separate **duration within span boundaries**, **wait intervals**, and **the portion of time not covered by child spans per the tool's calculation**. With parallel processing, you also have to consider overlapping intervals rather than adding or subtracting every duration.

This lesson uses hypothetical timelines to explain these concepts. How Datadog displays self time, execution time, or related statistics may depend on span type, view, and instrumentation. The calculations here are interval-reading models and do not claim every UI field uses the exact same algorithm.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain why elapsed duration differs from CPU time.
- Read inclusive time with child operations and scoped self time.
- Calculate child-span coverage without double-counting parallel intervals.
- Identify where pool, queue, network, or runtime waits may reside.
- Distinguish instrumentation gaps from evidence of CPU processing.
- Assess which operations sit on the path determining completion time.
- Choose metrics, logs, or profiling to test a latency hypothesis.

You should understand that a trace consists of spans with start times, durations, and relationships. This lesson does not require modifying production instrumentation.

## 2. Duration is elapsed time within the measured boundary

A simple model:

```text
Duration = end time - start time.
```

Within the same process, the tracer uses a timing mechanism suited to the runtime. Readers need to know where a span starts and ends, not just its name.

For example:

```text
Span checkout-handler starts when the handler receives execution.
It ends after completing the work wrapped by instrumentation.
```

That interval can include:

- Running application code.
- Waiting on a synchronous call.
- Waiting on a future or queue by design.
- Waiting on I/O, locks, or resources.
- Scheduling effects, pauses, or runtime conditions.

Span duration does not automatically classify those parts into CPU and wait.

### Elapsed time differs from CPU time

A thread calling `sleep` for 400 ms has roughly that elapsed time without using CPU continuously. A network call waiting for a response can also stretch out while CPU remains low.

Multiple threads running in parallel can consume more total CPU time than a single request's elapsed time. Both quantities have time units but measure different things.

Do not rename duration as CPU time just because a span carries a Java method name.

## 3. Inclusive time includes child operations

A parent span typically describes a broader phase than the child spans inside it. The parent's duration already includes elapsed time from child intervals within its boundaries.

Simple synchronous example:

| Span | Start | End | Duration |
| --- | --- | --- | --- |
| Parent handler | 0 ms | 1,000 ms | 1,000 ms |
| Child database | 100 ms | 350 ms | 250 ms |
| Child HTTP client | 400 ms | 850 ms | 450 ms |

Sum of parent and two child durations:

```text
1,000 + 250 + 450 = 1,700 ms.
```

1,700 ms is not how long the caller waited in this example. The child intervals already sit inside the parent's one second.

### Parent time not covered by the two children

In this model, the two children do not overlap and both lie inside the parent:

```text
Portion covered by child spans = 250 + 450 = 700 ms.
Remaining portion of parent = 1,000 - 700 = 300 ms.
```

300 ms is the part not represented by those two child spans. It may include processing in the parent, uninstrumented waits, or other activities.

There is no basis to call the entire 300 ms CPU computation.

## 4. Self time must be read according to the tool's definition

In a timeline model, a parent's self or exclusive time can be understood as the duration not covered by the relevant child span intervals.

A conceptual expression:

```text
Self time under the interval model
= parent duration
- length of the union of considered child intervals inside the parent.
```

The word "union" matters: overlapping intervals are counted only once.

In the real UI, confirm whether the metric refers to an individual span, service statistics, span types, or another execution model. Some views filter, group, or interpret relationships using their own rules.

### Self time does not mean no dependencies

If pool waiting occurs outside the database span, it can sit in the handler's remaining portion. If a library is uninstrumented, the entire dependency call may lack a child span.

High self time is a starting point for investigation, not definitive proof that application code is computing slowly.

### Low self time does not rule out caller-side issues

A long client span can include time from how the caller uses pools, request serialization, or connection paths, depending on integration boundaries.

Do not assign every millisecond in a span named after a dependency service to that dependency service's CPU time.

## 5. Parallelism: do not subtract the sum of child span durations

Suppose two calls run with overlap:

| Span | Start | End | Duration |
| --- | --- | --- | --- |
| Parent handler | 0 ms | 1,000 ms | 1,000 ms |
| Child A | 100 ms | 700 ms | 600 ms |
| Child B | 300 ms | 800 ms | 500 ms |

The sum of child durations is 1,100 ms. Subtracting it straight from the parent gives -100 ms, a meaningless result as self time in this model.

The two child intervals overlap from 300 to 700 ms, i.e., 400 ms. The union spans from 100 to 800 ms:

```text
Union length = 600 + 500 - 400 = 700 ms.
Parent portion outside union = 1,000 - 700 = 300 ms.
```

### How to read the timeline

```text
Parent: [0 ------------------------------------------------------ 1000]
A:            [100 ---------------------------- 700]
B:                        [300 ---------------------- 800]
```

The drawing illustrates relationships, not exact scale. The timestamp table is the basis for calculation.

You are measuring elapsed time on a shared request axis, not adding everything up as if it ran sequentially.

## 6. Multi-level nested spans can also be double-counted

Add a grandchild span C inside A:

```text
A: 100–700 ms.
C: 200–400 ms, an operation inside A.
```

If A was already used to determine the covered portion of the parent, adding C's duration again double-counts the portion inside A.

You need to know whether a calculation uses direct children, descendants, or relationships already resolved by the tool. Do not gather a flat list of every span in the service and subtract all durations from the root.

### Filtering spans can change how they are understood

A display mode can hide or collapse certain spans. What is hidden on screen is not necessarily absent from the data.

When reading self time or gaps, check filters and representation. Do not interpret a visual gap as if CPU was measured there.

## 7. Where wait time lives depends on instrumentation

Consider a database query operation:

```text
Waiting to acquire a connection from the pool.
Preparing the request or query.
Sending over the network.
Target receiving and processing.
Receiving and reading results.
Returning the connection per application mechanism.
```

One integration may wrap one set of steps, while another has different boundaries. The name "database query" is not enough to know every wait is inside the span.

| Hypothetical boundary | Reading consequence |
| --- | --- |
| Span starts after acquiring connection | Pool wait may sit outside the database span |
| Span wraps method including acquiring connection | Part of pool wait may sit inside that duration |
| Database source has separate telemetry | Can cross-check, but operations and time semantics must match |
| Client-side span only | Cannot cleanly separate network from server processing |

Confirm the scope of the instrumentation in use or add appropriate measurements. Do not assume one universal boundary for every database client.

## 8. Queue time and processing time differ

An asynchronous job can have these milestones:

```text
t0: job is accepted.
t1: placed into the queue.
t2: worker starts processing.
t3: worker finishes processing.
```

Conceptual quantities:

```text
Queue wait time = t2 - t1.
Worker processing time = t3 - t2.
Time from acceptance to completion = t3 - t0.
```

If the worker span only wraps `t2–t3`, a small duration does not rule out users waiting a long time in the queue.

### A producer span does not automatically measure the whole journey

A span ending when a message is pushed to a queue may only measure enqueuing. Using it as job completion time underestimates downstream waiting and processing.

Producer/consumer relationships may use parents or supported linking mechanisms per the model. Do not assume every background job is a child span fitting neatly within an HTTP request's lifetime.

### Clocks between systems must be considered

Computing durations from timestamps across multiple machines requires aligned clocks and matching milestone semantics. Clock skew can distort differences.

Prefer telemetry and mechanisms designed for queue measurement; note inaccuracies or limits rather than treating every timestamp subtraction as exact.

## 9. Async: causality does not always fit inside the parent interval

An HTTP handler can launch a background task and return a response. That task's span can continue after the handler finishes under the instrumentation model.

Example:

```text
HTTP handler: 0–200 ms.
Background task launched at 150 ms, running until 900 ms.
```

Do not subtract all 750 ms of the background task from the 200 ms handler. They do not share the same containment boundary as the synchronous example.

When calculating on an interval model, only the intersection with the parent's lifetime can relate in that way. However, how a tool represents self time for async relationships must be read according to its actual definition.

### Ending a span too early changes the question

If a method returns a future, the method span may only measure up to returning the future object, depending on the integration. To measure until the work completes, appropriate instrumentation lifecycles are needed.

Similarly, letting a span stay open after work finishes also skews duration. An operation name cannot fix an incorrect end point.

## 10. Path determining completion time

In a workflow with parallelism, improving one operation does not automatically make the request faster by that same amount.

Simple example:

```text
0–100 ms: shared preparation.
100–700 ms: branch A, 600 ms long.
100–800 ms: branch B, 700 ms long.
800–1,000 ms: post-processing after waiting for both branches.
```

The request finishes at 1,000 ms. In this model, branch B finishes later and determines when the final section begins.

### Optimizing A

If A drops from 600 to 200 ms while B stays unchanged, the final section still waits until 800 ms. Total time does not drop by the 400 ms saved on A.

### Optimizing B

If B drops from 700 to 500 ms, it finishes at 600 ms, but A still runs until 700 ms. The final section starts at 700 ms and the request drops to around 900 ms, holding other assumptions constant.

Improving B's duration by 200 ms only reduces the total by about 100 ms in this example. The determining branch can shift after optimization.

### Do not generalize from one span to all requests

Workflows, data, and scheduling can differ across requests. Cross-check multiple samples and aggregate metrics before deciding an optimization has service-wide impact.

The determining-path model helps form hypotheses; it does not replace post-change measurements.

## 11. Instrumentation gaps hold multiple possibilities

A long handler segment without child spans can contain:

- CPU computation.
- Lock or condition waiting.
- Thread pool waiting.
- Uninstrumented library operations.
- Serialization or data handling.
- Runtime pauses.
- Async work with disconnected context.

Do not pick one possibility just because it is familiar. Ask what data distinguishes them.

| Hypothesis | Evidence to examine |
| --- | --- |
| CPU computation | CPU metrics and profiling suited to what needs measuring |
| Pool wait | Pool metrics, acquire time, or suitable boundary instrumentation |
| Lock wait | Thread/runtime diagnostics or capable profiler |
| Uninstrumented dependency | Code, logs, and integration coverage |
| Runtime pause | Runtime telemetry at the relevant timestamp |
| Lost async context | Split traces, propagation config, and scope |

Tools can use sampling and have limitations. A profile not showing a stack in a sample is not enough to prove it never happens.

## 12. What does profiling add to duration?

Traces show operation structure and duration within span boundaries. Profiling can provide views of where a program uses CPU or waits, depending on profiler capabilities and profile type.

Distinguish CPU profiles from wall-time or other data types. Do not call every profile an exact nanosecond record of a request.

When cross-referencing:

- Do service, version, and environment match?
- Do the time ranges overlap?
- Is the workload representative of the request under investigation?
- What activity does that profile type measure?
- Is there a product-supported way to link profiles to spans or requests?

Do not turn on a new profiler or feature in production just to test without checking scope and overhead. In this lesson, the goal is choosing the needed evidence, not making that change.

## 13. A long client span does not prove the server processed slowly

An HTTP client span can include connecting, transferring data, waiting for a response, or reading the response per instrumentation boundaries.

The receiving server span may start after part of that time. If client duration exceeds server duration, the difference can relate to parts outside the server span or how measurement works.

Do not subtract the two durations and confidently call the result network latency unless you have confirmed:

- Are the two spans truly both sides of the same call?
- Are there proxies, retries, or intermediate requests?
- Are start/end boundaries equivalent?
- How do clocks, streaming, or body reading affect it?
- Is instrumentation missing or are spans mislinked?

Proper propagation helps find relationships, but it does not automatically make intervals from two integrations equivalent.

## 14. Read multi-machine timelines with appropriate caution

In-process duration and absolute timestamps used to position spans on a trace play different roles. Clock skew between machines can make intervals look shifted.

An interface may apply handling or display adjustments. Do not assume screen positions represent a perfect physical clock across every system.

When seeing a child span that appears to start before its parent or end unexpectedly late, check:

- Is the relationship async or a link?
- Are context and parent correct?
- Are there clock sync or timestamp unit issues?
- Was the span closed incorrectly in manual instrumentation?
- How does the tool display it, and which spans are missing?

Do not "fix" it by trimming durations or altering IDs by hand so the tree looks neat. Identify the cause and instrumentation contract.

## 15. Illustrative scenario: high handler self time

A handler has a duration of about 1,000 ms. Two sequential child spans cover only 300 ms. The remainder under the interval model is about 700 ms. Host average CPU is near baseline.

A premature conclusion is "700 ms of application code running CPU." A better workflow:

1. Confirm the span starts and ends at the right handler boundaries.
2. Check if child spans are filtered or missing due to coverage.
3. Check whether code acquires a connection before the database span starts.
4. Inspect queue, pool, thread, or runtime telemetry as available.
5. Cross-check logs with authorized request or trace context.
6. Add a small instrumentation boundary in a lab if needed to separate hypotheses.

Suppose inspection reveals 600 ms spent waiting for a connection outside the query span. Then the large self time contains substantial waiting.

This data supports investigating pools and what holds connections. It does not prove you must increase pool size; evaluate resources, config, transactions, and downstream load.

## 16. Illustrative scenario: total child time exceeds request

A 1,000 ms request has two child spans: A at 600 ms and B at 500 ms. An investigator adds them to 1,100 ms and reports bad data.

Check the timeline. If A is 100–700 ms and B is 300–800 ms, they overlap for 400 ms. There is no contradiction just from the sum of durations exceeding the parent.

Questions to ask next:

- Do the two branches actually run in parallel?
- Does the handler wait for both or only one branch?
- What happens after the join?
- Does any operation extend outside the parent's lifetime?
- Which branch determines completion in this sample?

Traces reflect relationships and time intervals. Summation must match the workflow, not just the row count in the spans table.

## 17. Comparing statistics across requests requires keeping the same definition

An average self time, P95 duration, or total child time across many requests can represent different aggregations.

Do not take:

```text
Parent P95 duration - Child P95 duration
```

and call the result P95 self time. The two percentiles can belong to different requests and do not support subtraction for that intended meaning.

Similarly, averaging per-instance P95 is not automatically the service-wide P95.

When self-time statistics are needed, check whether metrics or tools have an appropriate definition. If computing across lab traces, keep paired intervals per request before aggregating via a clear method.

### Sample sets may not represent all traffic

Retained traces are subject to sampling and data policies. A set full of slow requests cannot be called the latency distribution of all requests.

Use traces to understand sample mechanisms and use proper metrics to evaluate prevalence and service-wide impact.

## 18. Designing instrumentation to distinguish waiting from processing

There is no need to create spans for every method. Pick boundaries that help test hypotheses:

```text
Waiting to acquire resources, if measurement is needed and a suitable mechanism exists.
Executing a business phase.
Dependency calls.
Queue time or background processing per supported models.
```

Avoid naming a span "CPU work" when it includes unseparated I/O and waiting.

Ensure:

- Correct scope and parent context.
- Spans finish when the work completes per contract.
- Async, exceptions, timeouts, and cancellations are handled.
- No duplicates against auto-instrumentation.
- Attributes have bounded value sets; do not put request IDs in resource names.

Measure overhead and added data volume in a representative scope. Useful detail is detail that informs decisions, not the maximum number of spans possible.

## 19. Process for investigating a long span

1. Confirm the right service, env, version, resource, and sample request.
2. Read the span's boundary definition.
3. Inspect child spans and sequential, nested, or parallel relationships.
4. Separate what child intervals cover from what remains unexplained.
5. Check async, missing spans, or clock skew if the timeline looks unusual.
6. Form hypotheses about CPU, pools, queues, I/O, or runtime.
7. Pick metrics, logs, profiles, or diagnostics capable of distinguishing them.
8. Verify within the right timeframe and workload.
9. After action, measure impact on total duration alongside errors and traffic.

A child span dropping in duration is insufficient to confirm improved experience if it is not on the determining path, or if errors rose making requests fail faster.

Do not tune the system just because one timeline block has a large color bar. Tie evidence to the intended action.

## 20. Template for recording timing analysis

```text
Authorized trace / sample request:
Service / env / version / resource:
Time range and units:

Main span and measurement boundary:
Duration:
Relevant child intervals:
Relationship: sequential / parallel / async / link
How covered and remaining portions are calculated:
Self or execution time definition of the checked view:

Wait intervals with evidence:
Uninstrumented intervals:
CPU or runtime hypotheses:
Cross-referenced metrics / logs / profiles:
Clock or missing-data caveats to consider:

Operation on the completion-determining path:
Trial action and overall request outcome:
Limits on generalizing from the trace sample:
Next verification step:
```

Do not include secrets, sensitive payloads, or unnecessary process dumps in reports. Use reference IDs and lab data per appropriate permissions.

## 21. Thinking exercise

A parent span runs from 0 to 1,000 ms. Child A runs 100–700 ms, child B runs 300–800 ms. A child of A runs 200–400 ms. After waiting for A and B, the handler processes until 1,000 ms.

Answer:

1. What is the sum of durations A and B?
2. What is the length of the union of the two intervals?
3. What is the parent portion outside the union under the lesson's model?
4. Why do we not subtract the grandchild's 200 ms again?
5. Is the remaining portion guaranteed to be CPU time?
6. If A becomes faster while B stays the same and remains the later-finishing branch, how might the request change?
7. What evidence is needed to distinguish pool waiting from computation in the unspanned portion?
8. If background work continues after the parent finishes, how must the calculation and interpretation be revisited?

A satisfactory answer uses interval unions, respects boundaries, and does not turn unobserved parts into a causal conclusion.

## 22. Self-check

1. What does elapsed duration measure differently from CPU time?
2. How does parent duration include child spans in a synchronous model?
3. Why does self time in the interval model require union instead of sum?
4. How can an uninstrumented wait appear inside self time?
5. How do database or HTTP client boundaries decide which wait types sit inside?
6. How do queue wait, worker time, and end-to-end time differ?
7. How can async work and clock skew make a timeline require closer inspection?
8. Why does subtracting two P95s not automatically give the P95 of the remaining time?
9. What evidence is needed to conclude a span optimization reduced user impact?

Answer using concrete start, end, and overlapping intervals. Reading time accurately turns traces into a map for testing hypotheses while keeping clear what has been measured and what still needs data to explain.
