# Using Traces to Narrow Down Slow Calls or Dependencies

When an endpoint is slow, a latency chart shows the degree of degradation but does not pinpoint where requests spend time. A trace can reveal sequential calls, parallel execution, retries, or uninstrumented gaps. Reading those relationships correctly helps isolate the segment to investigate before changing configs or asking a dependency team to fix their system.

This lesson belongs to the **Correlation and Investigation** chapter and guides you through using Datadog APM traces to identify calls or dependencies related to latency. All services, spans, time ranges, and metrics below are constructed for the lab. The lesson does not send requests, generate load, edit instrumentation, run SQL, or change production.

## 1. Start from the Slow Endpoint and Scope

A sufficiently specific question:

```text
The order-creation endpoint of checkout-lab in prod, region lab-a,
version release-lab-b showed elevated latency during 02:00–02:15Z on 2026-11-29.
Need to know which time segment differs from normal requests of the same type.
```

This is a teaching scope, not a real incident.

Choose service, environment, resource/endpoint, absolute time range, and relevant dimensions. Searching only for “the slowest trace in the whole system” easily picks an outlier request that does not explain the user-facing issue.

Datadog APM Service/Resource pages provide graphs of requests, errors, latency, and paths to related traces. A resource is typically a service action such as an endpoint or query. [Resource Page Documentation](https://docs.datadoghq.com/tracing/services/resource_page/)

Keep two levels of evidence:

| Level | Question |
|---|---|
| Scoped distributions/metrics | How widespread is the issue and since when? |
| Specific trace | Where did the observed request travel and where did it wait? |

A trace clarifies structure; it does not by itself represent the rate of all traffic. An elevated percentile also does not by itself name the causal dependency.

## 2. A Span Is an Instrumented Interval

A trace stitches together related spans to describe an execution. A span has an identifier, start/end timestamps, attributes, and relationships to other spans; context propagation links work across components. [OpenTelemetry: Traces](https://opentelemetry.io/docs/concepts/signals/traces/)

During investigation, read:

| Attribute | Helps answer |
|---|---|
| Service | Component emitting the span |
| Operation/resource | Work being instrumented |
| Duration and timestamps | How long the measured interval was and what it overlaps |
| Parent/child or link | How tasks relate to one another |
| Status/error | Was an error recorded per instrumentation? |
| Host/container/version | Available runtime context |
| Peer/dependency metadata | Where the call is directed according to observed data |

Actual fields vary by SDK, integration, and span kind. A span's name is descriptive; it does not guarantee measurement boundaries match exactly what the reader imagines.

For example, a database call span may represent an instrumented client segment. It does not prove the entire duration was query execution time on the database server.

A slow HTTP request may not be marked as an error. Timeout errors can also be reflected differently on client and server; read messages, statuses, and measurement boundaries before interpreting.

## 3. Pick Slow Traces and Comparison Traces

An initial search in an environment with data:

```text
service:checkout-lab env:prod
```

Then use facets to select endpoint/resource, version, real region in the source, and time range. You can filter duration by a threshold matching the goal, then re-read the query.

Datadog distinguishes reserved fields like `service`, `env`, and `resource_name` from custom attributes typically prefixed with `@`. Use autocomplete and known events to check filtering syntax. [Trace Query Syntax Documentation](https://docs.datadoghq.com/tracing/trace_explorer/query_syntax/)

Select a sample set:

- Slow but successful requests.
- Failed or timed-out requests.
- Normal requests for the same endpoint/configuration.
- Samples from a comparison version/region if available and sufficiently similar.

Do not pick only the single request with the largest duration. It may involve a large payload, a different business branch, background work, or missing data.

Record trace ID, span under review, and timestamp. In a long trace, the span a user picks does not always match the root of the whole trace or the entry span measuring the endpoint's latency.

When comparing, match request type, environment, version, input data, and load conditions as far as verifiable. If they differ, state so clearly rather than assuming the same endpoint name means complete equivalence.

## 4. Read Trace View by Timeline and Relationships

Datadog Trace View provides Flame Graph, Span List, Waterfall, and Map. Waterfall places each span on a timeline; flame graph helps inspect structure alongside timing; you can focus a span and its descendants to read a relevant branch. [Trace View Documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/)

Recommended sequence:

1. Confirm the trace/span matches the scope under investigation.
2. Read the duration and response portion represented by the entry span.
3. Inspect long branches, repeated calls, gaps, and parallel sections.
4. Select a span to inspect operation/resource, dependency, and metadata.
5. Drill into children to find the segment explaining unusual time.
6. Compare against a normal trace before concluding.

Focusing only changes display; it does not remove spans outside the branch from the underlying data. When handing off, state clearly what was focused. [Focus on a span Documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/#focus-on-a-span)

Colors help identify groups, not a severity scale. A non-red span can still be slow; a short red span might just be a handled retry.

Fields such as “execution time” or percentages in the UI must be read according to their definitions. Do not treat a time column as CPU time just because it contains the word execution.

## 5. Do Not Sum Parent and Child Durations as Sequential Work

Lab trace example:

| Span | Offset from entry start | Duration |
|---|---|---:|
| Checkout entry | 0–1,000 ms | 1,000 ms |
| Payment client call | 100–850 ms | 750 ms |
| Payment server | 150–800 ms | 650 ms |
| Database call in payment | 300–700 ms | 400 ms |

Span durations overlap. Summing 1,000 + 750 + 650 + 400 = 2,800 ms is not the request latency.

Conceptual diagram:

```text
Checkout entry:  [----------------------------------------] 1000 ms
Payment client:     [------------------------------]         750 ms
Payment server:       [--------------------------]            650 ms
DB call:                    [----------------]               400 ms
```

Payment's duration already sits inside checkout's wait; database sits inside payment per the given model.

Ask which part explains entry latency, not which span creates the largest total when adding every layer. In particular, client/server spans of the same call can describe two sides of a single communication segment.

A long operation can include waiting for children, I/O wait, locks, thread scheduling, or uninstrumented work. Inclusive duration does not automatically equal the span's own code running on CPU.

## 6. Parallelism and the Response-Determining Path

Suppose a lab request does:

```text
0–100 ms: preparation.
100–800 ms: inventory call, 700 ms.
100–600 ms: pricing call, 500 ms, in parallel with inventory.
800–1000 ms: assemble results and return response.
```

If the request waits for both branches and there are no other gaps:

```text
Latency = 100 + max(700, 500) + 200 = 1000 ms.
```

Total duration of the two calls is 1,200 ms, but the shared wait segment is 700 ms.

If inventory drops from 700 to 400 ms, the wait segment becomes 500 ms and latency drops to 800 ms. Improving inventory by 300 ms only reduces latency by 200 ms in the model, because pricing becomes the constraint.

If the request only needs the first result or has work running after responding, the calculation differs. You must understand what condition the application awaits; parent/child relations alone do not describe all synchronization.

Use “response-determining path” as a way of reasoning from dependencies and application joins. Do not assume a critical path label exists in every APM Trace View or that every trace captures all join conditions.

With multiple close branches, improving one branch can turn another branch into the next bottleneck. Do not promise latency reduction equal to the full duration of the selected span.

## 7. Unexplained Time Is Not Automatically CPU

When children sit cleanly within a parent and overlap is known, you can analyze the portion of the parent not covered by child intervals. This is a model-based calculation, not automatically a CPU measurement.

Lab example:

```text
Parent: 1000 ms.
Child A: 100–500 ms.
Child B: 300–700 ms.

Union of child intervals: 100–700 ms = 600 ms.
Time outside union: 1000 - 600 = 400 ms.
```

Do not subtract the sum 400 + 400 and claim self time is only 200 ms, because the two children overlap by 200 ms.

The 400 ms outside the union may include code, waiting, or missing spans. If instrumentation does not cover a slow operation, this figure cannot tell what that operation is.

Datadog's Resource span summary describes execution based on active spans not waiting on children; that is an allocation according to the observed trace. Do not convert it directly into CPU utilization or machine processing time. [Span summary Documentation](https://docs.datadoghq.com/tracing/services/resource_page/#span-summary)

When unexplained time is large, the next step may be profiles, runtime/thread metrics, logs, or adding a targeted span. Choose the source based on a hypothesis instead of calling every gap “slow code.”
## 8. Distinguish Client, Server, and Inferred Dependency Views

A long client span states that the caller observed a long interval per instrumentation boundaries. If a corresponding server span exists, it adds the receiver's perspective. The two durations do not have to be equal.

Constructed example:

```text
Client call duration: 830 ms.
Server span duration: 720 ms.
Duration difference: 110 ms.
```

Do not immediately call 110 ms “network latency.” Examine span boundaries: connection setup, serialization/transmission, data handling, waiting on caller/receiver side, or uninstrumented intervals accounted for on either side.

If using start/end timestamps from different machines to lay out a timeline, clock skew and precision must also be considered. Do not shift spans arbitrarily by an invented offset just to make nesting look neat.

Datadog has inferred services to represent databases, queues, or third-party dependencies from outbound calls of instrumented services. Such a node does not mean the dependency has an SDK installed or full server-side spans. [Inferred services Documentation](https://docs.datadoghq.com/tracing/services/inferred_services/)

When only a client span exists, an honest statement is “the call to the dependency took 830 ms in this trace.” That is not enough to say the dependency server spent 830 ms executing code or that its CPU is overloaded.

Additional relevant evidence from the dependency, network, or runtime is needed. If it is an external system without observability access, keep that limitation explicit during handoff.

## 9. One Slow Call Differs from Many Small Calls

Three patterns to distinguish:

| Pattern | Sign in samples | Next question |
|---|---|---|
| One prolonged call | Single span with higher duration than normal cohort | What is it waiting on, which side has evidence? |
| Many repeated calls | Same resource/operation appears repeatedly | Does call count scale with input data size? |
| Retry/fallback | Multiple attempts tied to errors/timeouts or policy | Which attempts, under what condition, and what wait intervals? |

Lab example: 50 sequential queries at 12 ms each can create 600 ms of wait along the request path even if no single query is “very slow.”

If previously there were only 5 queries for the same input type, investigate why the call count grew. It may be an N+1 pattern, loop change, lost batching/caching, or a different business branch. Traces show the repetition pattern; design conclusions need code and input data support.

For retries, three calls may be three attempts of one operation, not three orders or three users. Preserve ordering, durations, and backoff when observable:

```text
Attempt 1: 200 ms, timeout.
Wait observed by source: 100 ms.
Attempt 2: 200 ms, timeout.
Wait interval: 200 ms.
Attempt 3: 100 ms, success.

Total sequential span in model: 800 ms.
```

Do not treat the final success as “the call only took 100 ms” if the question is how long the user waited. Also do not claim every gap between spans is backoff without evidence.

An error span on the first attempt may not cause the entry span to end in error. Conversely, no error flag on a span does not prove the business outcome succeeded.

Before proposing increased retries or timeouts, evaluate extra load, overall request deadlines, and side effects/idempotency per application workflows. This lesson only isolates the segment; it does not alter policies.

## 10. Slow Database: Find the Right Wait Layer

A database span name is a starting point, not a final conclusion. Mechanisms that may need checking:

| Hypothesis | Additional evidence needed |
|---|---|
| Waiting on app connection pool | Pool usage/wait, logs, or span measuring connection acquisition |
| Slow query execution on server | Corresponding database/query telemetry in the same window |
| Lock/blocking | Wait/lock evidence and involved transactions |
| Many repeated queries | Counts, resources, ordering, and calling logic |
| Slow connectivity/data transfer | Client span scope, network telemetry, and receiving side |
| Large result sets or post-query processing | Result size and app-side processing per sources |
| Missing instrumentation | Span boundaries and unmeasured segments |

Do not re-run production queries or impactful `EXPLAIN` statements just because you saw them in a trace. First use permitted observability sources; active diagnostic actions require proper permissions and procedures.

When APM and Database Monitoring are properly configured, Datadog can correlate the two sources to inspect queries and corresponding requests. Support depends on database, SDK, and propagation mode. [Correlate Database Monitoring and Traces Documentation](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/)

Example assessment:

```text
In the inspected traces, the client database call interval is long.
There is no separate span for pool acquisition in these samples.
Must cross-check pool metrics and DBM/query evidence in the same scope before
attributing all time to server-side query execution.
```

If DBM lacks matching query data, note it explicitly. Do not infer “the database has no errors” just from failing to find one sample.

When sharing, avoid copying bind values, customer data, or sensitive SQL/log contents into broad-access tickets. Keep enough resource/query identity for the responsible team to trace it.

## 11. Asynchronous Work and Queues Need a Separate Timing Model

An HTTP request can enqueue work and respond immediately while background processing happens afterward. Entry latency does not equal end-to-end business completion time.

Lab example:

```text
HTTP request: 0–100 ms, publishes message and returns accepted.
Message starts processing at 3000 ms.
Consumer processes 3000–3500 ms.
```

There are three different questions:

- How long did the caller wait for the HTTP response?
- How long did the message wait before being picked up by a consumer?
- How long from initial request to business outcome completion?

Do not add or subtract timestamps across different sources to compute exact queue age without understanding clock and timestamp semantics.

Span links help connect related work lacking a standard parent/child relationship, including async or batch work, within the same or across traces. Instrumentation and supporting data are required. [Span Links Documentation](https://docs.datadoghq.com/tracing/trace_collection/span_links/)

A link expresses an instrumented relationship; it does not replace impact verification criteria or business end-to-end definitions.

If context is lost across a queue, the consumer side may appear as a separate trace. Datadog trace context propagation passes tracing identifiers and context across components; check extract/inject and relevant integrations before concluding no downstream work happened. [Trace Context Propagation Documentation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/)

Do not stitch traces together just because they are close in time and share similar names. Use context/links/message identity aligned with permissions and data policies.

## 12. Compare Multiple Traces to Identify Repeating Patterns

After spotting a suspected branch in one trace, inspect a set within a comparable scope. Keep slow/normal, failed/successful, and version/configuration cohorts clear.

Lab table template:

| Cohort | Entry latency | Call count | Related call duration | Limitation |
|---|---:|---:|---:|---|
| Normal | 250 ms | 5 | Short queries | Same endpoint, roughly similar payload |
| Slow type 1 | 1,200 ms | 5 | One very long client call | Needs server/pool evidence |
| Slow type 2 | 1,100 ms | 60 | Each call small | Suspected repeated-call pattern |
| Slow type 3 | 1,500 ms | 8 | Insufficient to explain entry | Need to inspect waits/local instrumentation |

Numbers are teaching assumptions, not statistical results.

If only one cohort shows call count scaling with payload, prioritize loop/batching hypotheses. If call count matches yet one call stretches out, prioritize questions about that segment and runtime conditions. If the wait is uninstrumented, another source is needed.

The Resource Page has a span summary and dependency view to inspect patterns across traces; some breakdowns use sampled data. Read the source and denominator before generalizing to all requests. [Resource Page and Avg Time per Request Documentation](https://docs.datadoghq.com/tracing/services/resource_page/#avg-time-per-request)

Do not average group p95s and call that the overall p95. Do not substitute summed span durations for entry latency.

A pattern can identify a mechanism even before prevalence is established. To claim “most slow requests are caused by X,” you need an appropriate dataset and counting method.

## 13. Use Trace Queries to Search Relationships Across Services

Regular span queries apply conditions to individual spans; you should not require one span to belong to both checkout and payment.

Datadog Trace Queries allow defining multiple span queries and joining them by relationship. `a && b` requires co-occurrence; `a -> b` requires a upstream of b; `a => b` requires direct parent. [Trace Queries Documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/)

Lab example in the corresponding editor:

```text
Span query a:
service:checkout-lab env:prod

Span query b:
service:payment-lab env:prod status:error

Traces matching:
a -> b
```

The query asks for traces containing a checkout span upstream of a payment error span. It does not prove payment is root cause or that all checkouts fail.

Choose indirect (`->`) when intermediate client spans or branches sit between checkout entry and payment. Using direct (`=>`) just because “the two services call each other” can miss traces with different structures than expected.

Trace-level filters like `trace_duration:>2s` can be added where supported. Read the view's duration accurately; a root-span-derived duration does not always equal the sum of all async work. [Trace-level filters and trace list Documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/)

When a query returns no results, check scope, context, retained data, and structure. Absence in the searchable set does not prove the call path never occurred.

## 14. Pivot to Logs, Profiles, and Infrastructure by Hypothesis

Traces show where to look next. Choose the source based on the question to answer:

| What remains unclear | Source that can help when configured |
|---|---|
| Retries, deadlines, error messages, or effective config | Logs correlated to trace/span |
| Local segment spending CPU or runtime wait | Profiles, thread/runtime telemetry |
| Queries/waits on database | DBM and database sources |
| Host/container under resource pressure | Scoped infrastructure/runtime metrics |
| Connectivity issues | Supported network telemetry |
| Did the new version differ? | Deployment/version and source metadata |

Datadog log correlation relies on trace/span IDs along with properly parsed service/env/version. Logs and traces are sampled independently, so a log with a trace ID can still point to a trace that was not retained. [Correlate Logs and Traces Documentation](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

Do not switch to querying all logs in the same minute and assume every error found belongs to that request. Keep IDs, service, timezone, and relevant window.

When APM and Continuous Profiler are enabled on supported runtimes, you can jump from a span to Profiles to inspect code/thread activity in that interval. Language/platform prerequisites must be checked. [Investigate Slow Traces or Endpoints Documentation](https://docs.datadoghq.com/profiler/connect_traces_and_profiles/)

Lack of a span-linked profile does not prove the app uses no CPU. It may be due to collection scope or profiling not being enabled/compatible.

High host CPU alongside a slow trace is still only a clue. Verify the exact process/container, window, other workloads, and mechanism before concluding CPU is the slowdown point.
## 15. Retain Limitations of Sampling, Missing Traces, and Instrumentation

A visually complete trace may still not cover every application operation. Spans for locks, pools, unsupported libraries, async paths, or uninstrumented services may be missing.

Datadog separates ingestion and retention; there are filters keeping specific spans and filters keeping entire traces as appropriate. Understand the searchable dataset instead of treating selected traces as a record of all traffic. [Trace Retention Documentation](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/)

Signs to inspect:

| Sign | What must not be concluded |
|---|---|
| Client span without server child | Server definitely did not receive the request |
| Parent has large gap without children | All of it is local CPU |
| Branch appears as separate trace | Unrelated to original request |
| Trace not found from log ID | Log correlation is definitely misconfigured |
| Only very slow traces appear | Most production traffic is this slow |
| Graph does not draw a segment | That segment does not exist in the system |

For very large traces, Trace View may use preview mode and display only part of the trace initially. Check view state and unexpanded data before counting or calling a branch uninstrumented. [Trace preview Documentation](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/#trace-preview)

APM trace metrics and found trace samples can differ in coverage; some sampling configurations upstream of metric calculation also affect totals. Read your organization's collection pipeline. [Trace Metrics and sampling impact Documentation](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/)

Do not turn on retaining all traces indefinitely just to fill one unclear question. Specify the segment needing instrumentation/retention, investigation duration, and sensitive data considerations to balance evidence against cost.

If proposing a new span, document the measured operation, start/end boundaries, context relationship, and genuinely needed attributes. An overly broad span named “database” will not separate pool wait from query execution if its boundaries still wrap both.

## 16. Workflow for Narrowing Down and Handing Off Hypotheses

A workflow applicable to each endpoint:

### 16.1. Confirm the Issue at Overview Level

Pick absolute time range, service/env/resource, version, or region appropriately. Record latency/errors/traffic and known coverage.

The goal is confirming what needs explaining: tail latency shifted, all requests slow, or just one cohort. Do not begin by blaming a prominent dependency name on the map.

### 16.2. Pick Samples and Read Execution Paths

Open slow, error, and normal traces of the same type. Confirm the relevant entry span then inspect the waterfall, rather than simply sorting all spans by duration.

Note ordering, overlap, joins, retries, and unmeasured segments. Distinguish increased call count from increased duration per call.

### 16.3. Isolate the Segment Explaining the Difference

Compare against baseline:

```text
Observation:
Call count is roughly similar, but the inventory client call stretched out.

What is supported:
The inventory wait lies on the response-determining path in the viewed samples.

Undetermined:
How much is caused by client side, network, or inventory server.
```

This is a scoping conclusion, not yet a root cause.

### 16.4. Choose the Next Verification Check

Build a hypothesis table:

| Hypothesis | Evidence to check |
|---|---|
| Dependency server slow | Server spans/metrics for same request and scope |
| Caller-side pool contention | Pool wait, thread/runtime evidence |
| Network/connectivity | Telemetry matching endpoint pair and window |
| Many calls due to logic | Counts, inputs, and code path |
| Retries creating wait | Attempts, errors, backoff, and deadlines |
| Uninstrumented local work | Profiles or targeted spans |

Do not run every tool at once. Pick the check best able to distinguish key hypotheses.

### 16.5. Delegate with a Specific Question

Constructed handoff note:

```text
Need inventory team to help verify:
In TRACE-LAB-04, the inventory client call took 800 ms;
corresponding server span took 720 ms per lab data.

Samples in the same scope show this branch usually finishes after pricing,
so it affects when checkout responds.
Not attributing the 80 ms difference to network yet.

Please inspect server wait/query/runtime in the recorded window,
cross-checking relevant IDs and versions.
Checkout owner continues tracking impact and comparison samples.
```

Handing off a question with evidence enables better coordination than “inventory caused errors.” Do not shift blame just because a service name appears in a trace.

## 17. Exercise: Checkout with a Slow Inventory Branch

The exercise uses constructed data. No request sending or load testing is needed.

### 17.1. Provided Slow Trace

Scope: `checkout-lab`, `prod`, region `lab-a`, one order-creation request in the selected window.

| Lab span/segment | Offset from entry start | Duration |
|---|---|---:|
| Checkout entry | 0–1,600 ms | 1,600 ms |
| Validate | 0–100 ms | 100 ms |
| Inventory client | 100–900 ms | 800 ms |
| Inventory server | 140–860 ms | 720 ms |
| DB call in inventory | 200–760 ms | 560 ms |
| Pricing client | 100–600 ms | 500 ms |
| Assemble | 900–1,100 ms | 200 ms |
| Persist | 1,100–1,500 ms | 400 ms |
| Serialize/response | 1,500–1,600 ms | 100 ms |

The model assumes checkout awaits both inventory and pricing before assemble; other segments are sequential per the table. Do not assume all real traces follow this model.

### 17.2. Compute Entry Time Respecting Overlap

```text
100 + max(800, 500) + 200 + 400 + 100 = 1600 ms.
```

Inventory server and DB call already fall inside the corresponding client interval in the model; do not add 720 and 560 onto entry latency.

In the parallel section, inventory ends 300 ms after pricing. If inventory client drops from 800 to 300 ms while everything else stays unchanged:

```text
100 + max(300, 500) + 200 + 400 + 100 = 1300 ms.
```

The client call dropped 500 ms, yet entry dropped only 300 ms because pricing becomes the branch determining the join.

Learners must explain why the claim “reducing inventory by 500 ms reduces checkout by 500 ms” is incorrect in this model.

### 17.3. Explain Client and Server Perspectives

The inventory client/server duration gap is 80 ms. Write one observation and one limitation:

```text
Observation:
Client call took 800 ms, corresponding server span took 720 ms.

Limitation:
Insufficient boundaries and data to call 80 ms network latency.
Need to inspect instrumentation, time outside server span, and additional sources.
```

The 560 ms DB call is also not automatically pure query execution on the database server. State the evidence desired to separate query wait, pool acquisition, and execution.

### 17.4. Compare with a Normal Trace

Suppose a baseline of the same type in the lab has:

```text
Validate: 100 ms.
Inventory client: 180 ms.
Pricing client: 200 ms, in parallel with inventory.
Assemble: 50 ms.
Persist: 100 ms.
Serialize: 50 ms.

Entry per model: 100 + max(180,200) + 50 + 100 + 50 = 500 ms.
```

The slow trace differs in more than just inventory: pricing, assemble, and persist are also longer. A scoping conclusion should note all changed segments and prioritize per goal, rather than dropping facts to preserve a single-cause story.

You can ask what load/configuration change could explain multiple segments simultaneously. A common-cause hypothesis still needs evidence.

### 17.5. Introduce a Many-Call Trace into the Scenario

Another lab trace has 50 sequential database calls of 12 ms each; work before/after is measured separately. It can be slow from total call count even without a single 560 ms call.

Learners must choose a different investigation path: input item count, batching/caching, code path, and call count per cohort. Do not use “find the single slowest query” for every trace.

### 17.6. Add Sample Set Limitations

Suppose you inspected 10 traces selected for being slow; 8 have a long inventory branch. Do not call that “80% of all production requests are slowed down by inventory.”

Appropriate conclusion:

```text
Of 10 slow samples selected, 8 show a long inventory branch per lab criteria.
An appropriate dataset and sampling method are needed to estimate prevalence in traffic.
These samples suffice as a clue to prioritize mechanism checks, not for system-wide rates.
```

If only 2% of requests in an appropriate overview source exceed the slow threshold, keep that 2% tied to the overview source rather than the 10 selected traces.

### 17.7. Exercise Deliverable

Prepare a brief with scope, lab trace/span IDs, timeline, overlap calculation, prioritized segment, and two open hypotheses. For each hypothesis, record next evidence and appropriate contact.

No code edits or database queries are required. The exercise evaluates scoping ability and clarity of handed-off investigation questions.

## 18. Common Trace-Reading Mistakes

| Mistake | Appropriate handling |
|---|---|
| Longest span is always root cause | Read boundaries, children, waits, and mechanisms |
| Entry duration equals sum of all spans | Remove parent/child double-counting and overlap |
| Reducing a parallel branch reduces entry by the same amount | Inspect joins and competing branches |
| Time outside children is CPU time | Inspect waits, runtime, and missing instrumentation |
| Client duration minus server duration is network | Verify boundaries and measurement sources |
| Dependency node means instrumented server | Distinguish inferred services from server-side evidence |
| One slow trace proves all requests are slow | Cross-check distributions and sample sets |
| Multiple database spans mean multiple user actions | Keep calls/attempts/requests/transactions distinct |
| Final retry passing means no problem | Read total duration, extra load, and prior failures |
| Non-red trace means not slow | Inspect latency independently of error status |
| Missing child means operation did not happen | Check instrumentation, context, retention, and preview |
| Root duration is always end-to-end business time | Define response, async, and post-response work |
| High host CPU proves span code is CPU-bound | Verify process, scope, and profiles/runtime |
| Single-span query must belong to two services | Use multi-span relationships when needed |
| Identically named dependency means same environment | Check env, endpoint/peer, and identity |

If a conclusion goes beyond the data, narrow the statement and document the next check. Correctly isolating a boundary is already meaningful progress.

## 19. Handoff Template and Completion Criteria

Constructed template:

```text
Question / feature:
Service / env / region / resource / version:
Absolute time range, timezone:
Overview source and coverage:

Trace ID / entry span / selected span:
Duration being explained:
Sequential / parallel branches / join conditions:
Client / server / inferred dependency:
Call count / attempts / retries:
Overlap and calculation:
Uninstrumented or unobserved segments:

Slow / error / normal comparison samples:
Differing conditions across samples:
Confirmed observations:
Hypotheses to test:
Supporting / refuting evidence:
Next source: logs, profiles, DBM, runtime, network, or code:
Owner and questions needing support:
Sampling / retention / context / clock limitations:
Evidence links and review milestone:
```

Learners complete the lesson when they can read a trace along its execution path, distinguish inclusive duration from self time, and handle parent/child and parallelism accurately. For the lab exercise, they must calculate 1,600 ms accurately, explain client/server limitations, and show why a single long call pattern differs from many short calls.

Traces move the question from “the service is slow” to a specific request segment and a testable set of hypotheses. Keep scope, timing relationships, and evidence limits intact to isolate slow calls while leaving unverified causes open.
