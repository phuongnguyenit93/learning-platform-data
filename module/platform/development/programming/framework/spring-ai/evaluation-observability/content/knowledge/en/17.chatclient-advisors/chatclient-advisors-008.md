# Avoiding Double Counting of Time or Call Counts Across Layers

## 1. Why do AI dashboards often display seemingly contradictory numbers?

A single user request passes through multiple layers:

1. An HTTP controller receives the request.
2. A service calls `ChatClient`.
3. `ChatClient` executes the advisor chain.
4. Advisors may invoke RAG, memory, or inner advisors.
5. `ChatModel` sends a request to the model provider.
6. The model requests tools, the app executes them, and then calls the model again.
7. The result returns to the service and HTTP response.

Each layer can emit its own observation, span, or timer. One `ChatClient` call may take 3 seconds; an advisor span may also be nearly 3 seconds; model spans may add up to 1.8 seconds; tool spans may add up to 0.7 seconds. Summing all of these figures causes the dashboard to report over 8 seconds for a request that actually took only 3 seconds.

This is not necessarily an instrumentation bug. The layers are measuring **different boundaries**, and many measurements include the durations of inner layers.

Similarly, one user turn can generate one `ChatClient` invocation, three model operations, two tool executions, and many advisor invocations. Summing those counts into "total AI calls" mixes incompatible units.

This lesson belongs to the **ChatClient and Advisors** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches how to evaluate Spring AI applications using datasets, relevance, fact checking, and RAG/tool calling tests, while measuring metrics, traces, cost, and latency to pinpoint root causes of regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to:

- Explain why `ChatClient`, advisor, model, and tool durations can nest inside one another.
- Distinguish inclusive duration, self time, and wall-clock duration.
- Accurately count `ChatClient` invocations, model operations, tool executions, and advisor invocations.
- Read `seconds_sum` and `seconds_count` series without double counting.
- Compute means, rates, and percentiles at the right layer.
- Avoid double counting token usage and misattributing metrics to spans.
- Design dashboards, trace reviews, and evaluation budgets using consistent units of measurement.

## 2. Start by defining the unit of measurement

Before writing PromQL or building dashboards, define what each metric counts.

| Unit | When is one unit recorded? | Question it answers |
|---|---|---|
| HTTP request | One request enters an endpoint | How many times did users/APIs call the app? |
| User turn | One logical conversation turn | How many turns did users ask the assistant? |
| `ChatClient` invocation | One `call()` or `stream()` invocation | How many times did `ChatClient` execute? |
| Advisor invocation | One actual advisor execution | How many times did the advisor run? |
| Model operation | One `ChatModel.call()` or `stream()` call | How many times was the model called? |
| Model round | One iteration of a tool/recursive loop | How many model turns did orchestration run? |
| Tool execution | One application execution of a tool | How many times did tools actually run? |
| Vector operation | One add/query/delete/upsert call | How many times was the vector store accessed? |

These units have one-to-many relationships. For example:

~~~text
1 HTTP request
  1 user turn
    1 ChatClient invocation
      3 advisor invocations of the same advisor due to a recursive loop
      3 ChatModel operations
      2 tool executions
      1 vector query
~~~

There is no valid addition such as:

~~~text
1 ChatClient + 3 models + 2 tools + 3 advisors = 9 AI calls
~~~

The number 9 represents neither user turns, `ChatClient` invocations, model operations, nor tool executions. If you ever need a "total operations" metric, explicitly define which operation kinds are included and why summing them makes sense.

## 3. At which boundaries does Spring AI measure time?

Spring AI uses Micrometer Observation for its core components. Common observations:

| Observation | Measurement boundary | Meaning of duration |
|---|---|---|
| `spring.ai.chat.client` | `ChatClient` `call()` / `stream()` | Duration to complete the entire invocation |
| `spring.ai.advisor` | One advisor execution | Advisor duration, including inner advisors it calls |
| `gen_ai.client.operation` | `ChatModel` `call()` / `stream()` | Duration until the model operation completes |
| `spring.ai.tool` | Tool execution | Duration of tool execution |
| `db.vector.client.operation` | `VectorStore` operation | Duration of the vector store operation |

Crucially, an advisor observation is defined to measure advisor time **including the time of inner advisors**. The `ChatClient` observation measures the full invocation. Model and tool observations measure more specific operations.

Therefore, these timers are not independent segments to sum together. Spring AI documentation confirms `ChatClient` measures the full invocation, while advisors include the duration of inner advisors.

## 4. Inclusive duration: outer layer time includes inner layers

Suppose a processing chain has this structure:

~~~mermaid
flowchart TD
    A["ChatClient observation<br/>3.2 s"] --> B["Session advisor<br/>3.1 s"]
    B --> C["ToolCallingAdvisor<br/>2.6 s"]
    C --> D["ChatModel operation #1<br/>0.7 s"]
    C --> E["Tool execution #1<br/>0.3 s"]
    C --> F["ChatModel operation #2<br/>0.6 s"]
    C --> G["Tool execution #2<br/>0.4 s"]
    C --> H["ChatModel operation #3<br/>0.5 s"]
~~~

Durations in the diagram are illustrative examples. The `ChatClient` span measures the entire invocation. The session advisor includes inner advisors and models. `ToolCallingAdvisor` can encompass the model/tool loop it orchestrates.

This is **inclusive duration**:

- The parent span measures from when the outer operation starts until it finishes.
- Child spans measure specific operations occurring inside.
- A single time interval can appear inside the duration of multiple layers.

If `ChatClient` takes 3.2 seconds and an advisor takes 3.1 seconds, the application did not spend 6.3 seconds. Most of the advisor's 3.1 seconds already sits inside the 3.2 seconds of `ChatClient`.

### 4.1. Example of a single request

A hypothetical trace:

| Span | Start | End | Duration |
|---|---:|---:|---:|
| ChatClient | 0 ms | 3,200 ms | 3,200 ms |
| Session advisor | 10 ms | 3,150 ms | 3,140 ms |
| ToolCallingAdvisor | 500 ms | 3,100 ms | 2,600 ms |
| Model operation 1 | 520 ms | 1,220 ms | 700 ms |
| Tool execution 1 | 1,230 ms | 1,530 ms | 300 ms |
| Model operation 2 | 1,550 ms | 2,150 ms | 600 ms |
| Tool execution 2 | 2,160 ms | 2,560 ms | 400 ms |
| Model operation 3 | 2,580 ms | 3,080 ms | 500 ms |

Total model time is 1,800 ms. Total tool time is 700 ms. Those two totals are distinct operation-level aggregations useful for analyzing where time goes.

However, if you sum:

~~~text
3,200 + 3,140 + 2,600 + 1,800 + 700 = 11,440 ms
~~~

the result is not request latency. The same time intervals have been counted multiple times across nested layers.

## 5. Not all child spans run sequentially

Even when looking solely at child spans, summing durations can still be wrong because children may run in parallel.

Example of two tools executing concurrently:

~~~text
ChatClient invocation: 0 ------------------------- 2.0 s

Model operation:       0.1 ---- 0.7 s
Tool lookupOrder:                    0.8 ---- 1.5 s
Tool getShipment:                    0.8 -------- 1.9 s
Final model operation:                         1.9 -- 2.0 s
~~~

Tool `lookupOrder` took 0.7 seconds; `getShipment` took 1.1 seconds. The sum of both tool durations is 1.8 seconds, yet the batch wait interval is only about 1.1 seconds because the two tools overlapped.

Distinguish three concepts:

- **Wall-clock duration:** elapsed time from when an operation starts until it finishes.
- **Inclusive duration:** span duration, which can encompass child span durations.
- **Summed operation duration:** sum of individual operation durations; can exceed wall-clock duration when operations run in parallel or nest.

Never substitute summed operation duration for wall-clock latency.

## 6. Self time: the time belonging solely to a span

To see how much time a layer spends outside its child operations, compute **self time**.

Conceptually:

\[
SelfTime(parent) =
Duration(parent) - UnionDuration(directChildren)
\]

where `UnionDuration` is the length of the union of child span intervals after:

1. Clipping child intervals to the parent's bounds.
2. Sorting intervals by start time.
3. Merging overlapping intervals.
4. Summing the lengths of the merged intervals.

Never subtract the sum of durations of all descendants. If two children run in parallel, summing their durations subtracts the overlapping time twice.

Example:

~~~text
Parent: 0 ---------------- 1000 ms
Child A:      100 ----- 500 ms
Child B:                400 -------- 800 ms

Duration parent = 1000 ms
Duration A      = 400 ms
Duration B      = 400 ms

Union(A, B)     = 700 ms  (100 -> 800)
Self time       = 1000 - 700 = 300 ms
~~~

Computing `1000 - 400 - 400` yields 200 ms, off by 100 ms because the `400–500 ms` interval was subtracted twice.

Self time is only trustworthy when traces contain complete child spans and accurate parent–child links. If sampling, async context propagation, or exporters drop spans, missing time can be mistaken for parent self time.

## 7. Reading Timers: count and sum belong to one operation type

A Micrometer `Timer` measures both duration and frequency of an event. At minimum, a timer provides:

- `count`: number of recorded operations.
- `totalTime`: total duration of recorded operations.
- Depending on backend, also max, percentiles, and histogram buckets.

With Prometheus, the Spring AI metrics reference uses series shaped like:

| Series | Meaning |
|---|---|
| `*_seconds_count` | Number of completed operations |
| `*_seconds_sum` | Total duration of completed operations |
| `*_seconds_max` | Maximum duration in the time window |
| `*_active_count` | Number of operations currently running at scrape time |

`active_count` is a gauge of in-flight operations; it differs from the count of completed operations. Never add `active_count` to `seconds_count` as if they belonged to the same event set.

### 7.1. A large sum does not mean one request was slow

Suppose over five minutes:

- 1,000 `ChatClient` invocations.
- Total `ChatClient` time is 3,200 seconds.
- Mean `ChatClient` duration is 3.2 seconds.

`gen_ai_chat_client_operation_seconds_sum` is the cumulative time across all 1,000 invocations in the window, not the duration of any single invocation.

Meter naming note: the `ChatClient` observation is named `spring.ai.chat.client`, yet Spring AI 2.1.0 exports the `ChatClient` timer under base metric `gen_ai.chat.client.operation`. In Prometheus, this normalizes to `gen_ai_chat_client_operation_seconds_sum/count`. Do not guess series names simply by replacing dots in the observation name.

Similarly, `gen_ai_client_operation_seconds_sum` is the total duration of all model operations recorded in that metric series.

To compute mean duration:

\[
MeanDuration = \frac{\Delta Sum}{\Delta Count}
\]

In Prometheus, typically divide `rate(sum)` by `rate(count)` over the same window.

## 8. Counts across layers cannot be added together

Spring AI metrics count distinct units:

| Metric prefix | What count measures | What NOT to mistake it for |
|---|---|---|
| `gen_ai_chat_client_operation_seconds_count` | Completed `ChatClient` calls/streams | Number of model calls |
| `spring_ai_advisor_seconds_count` | Advisor executions | Number of user turns |
| `gen_ai_client_operation_seconds_count` | Model operations | Number of `ChatClient` calls |
| `spring_ai_tool_seconds_count` | Tool executions | Number of model rounds |
| `db_vector_client_operation_seconds_count` | `VectorStore` operations | Number of user-level RAG requests |

The Spring AI 2.1.0 stable metrics reference explicitly lists the `ChatClient`, `ChatModel`, and `VectorStore` series. Advisor and tool observations are documented on the Observability page; when `DefaultMeterObservationHandler` converts completed observations into `Timer` meters, base meter names typically follow observation names `spring.ai.advisor` and `spring.ai.tool`. Because final series names also depend on Spring Boot, registries, and meter filters, verify them at `/actuator/metrics` before using the queries below.

One `ChatClient` invocation can trigger three model operations, two tool executions, and many advisor invocations. Thus, differing counts across layers are completely valid.

For example, 1,000 `ChatClient` invocations can generate:

| Metric | Count |
|---|---:|
| ChatClient invocations | 1,000 |
| Advisor invocations | 4,200 |
| Model operations | 1,850 |
| Tool executions | 1,120 |
| VectorStore operations | 760 |

Do not sum them to 8,930 and call it "number of AI requests". Keep each count in its own unit.

### 8.1. One ChatClient invocation can call the model multiple times

With `ToolCallingAdvisor`, one `ChatClient` call can contain multiple model operations. One model response can also request multiple tool calls. Therefore:

- `ChatClient` count measures invocations.
- Model operation count measures how many times `ChatModel` was called.
- Tool count measures how many times tools ran.
- Advisor count measures how many times advisors ran.

If the application orchestrates loops itself via multiple `ChatClient` calls, one user turn can generate multiple `ChatClient` invocations. Clarify whether the loop is managed by the framework or the service layer before designing dashboards.

## 9. Pick one canonical source for each operational question

You do not need to discard metrics from other layers. Pick the metric matching the question:

| Question | Recommended source |
|---|---|
| How long did users wait for a `ChatClient` call? | `spring.ai.chat.client` |
| How long did the model provider take per call? | `gen_ai.client.operation` |
| How long did a specific tool take? | `spring.ai.tool` |
| Which advisor took the most inclusive time? | `spring.ai.advisor` |
| How long did a `VectorStore` query take? | `db.vector.client.operation` |
| How long did the HTTP endpoint take to complete? | HTTP server observation |
| How many model operations per user turn? | Model operation count divided by `ChatClient` count, under the same scope |
| How many tool executions per `ChatClient`? | Tool execution count divided by `ChatClient` count, under the same scope |

For example: if the SLA covers how long users wait for a `ChatClient` answer, use `ChatClient` duration as the canonical source. Use model/tool/advisor durations to diagnose root causes when the SLA degrades.

Never replace a `ChatClient` SLA with model duration. Model duration excludes advisors, tools, memory, vector retrieval, and other overhead.

## 10. Computing mean latency properly at each layer

Spring AI's metrics reference provides Prometheus series. Mean duration of `ChatModel` calls can be computed as:

~~~promql
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_sum{gen_ai_operation_name="chat"}[5m])
)
/
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_count{gen_ai_operation_name="chat"}[5m])
)
~~~

Mean `ChatClient` duration:

~~~promql
sum(rate(gen_ai_chat_client_operation_seconds_sum[5m]))
/
sum(rate(gen_ai_chat_client_operation_seconds_count[5m]))
~~~

Mean tool duration by tool:

~~~promql
sum by (spring_ai_tool_definition_name) (
  rate(spring_ai_tool_seconds_sum[5m])
)
/
sum by (spring_ai_tool_definition_name) (
  rate(spring_ai_tool_seconds_count[5m])
)
~~~

These queries compute the mean over operations of **that specific metric**. Never add `ChatClient` sum, model sum, and tool sum together and divide by a shared count.

If your metrics backend or Spring Boot version exports different series names, check `/actuator/prometheus` or your actual registry before deploying queries.

## 11. Computing operations-per-ChatClient-invocation ratios

The following ratios help detect abnormal loop growth:

### 11.1. Mean model operations per ChatClient invocation

~~~promql
sum(rate(gen_ai_client_operation_seconds_count{gen_ai_operation_name="chat"}[5m]))
/
sum(rate(gen_ai_chat_client_operation_seconds_count[5m]))
~~~

### 11.2. Mean tool executions per ChatClient invocation

~~~promql
sum(rate(spring_ai_tool_seconds_count[5m]))
/
sum(rate(gen_ai_chat_client_operation_seconds_count[5m]))
~~~

### 11.3. Advisor invocations per ChatClient invocation

~~~promql
sum(rate(spring_ai_advisor_seconds_count[5m]))
/
sum(rate(gen_ai_chat_client_operation_seconds_count[5m]))
~~~

These ratios are only meaningful when numerator and denominator share the exact same environment, time window, traffic scope, and instrumentation. If some `ChatModel` calls occur directly outside `ChatClient`, model counts are no longer a strict subset of `ChatClient` counts.

These are **average ratios**, not per-request operation counts. To spot the single request that made 8 model calls while most made 1–2, you need traces or per-invocation event records.

## 12. P95 and histograms: never subtract percentiles across layers

Suppose:

- P95 `ChatClient` latency = 3.5 seconds.
- P95 `ChatModel` operation latency = 1.2 seconds.

Never deduce P95 advisor/tool overhead via:

~~~text
3.5 - 1.2 = 2.3 seconds
~~~

`ChatClient` P95 and model-operation P95 can come from different requests. One `ChatClient` call can span multiple model operations, and the P95 across all model operations does not match the model time inside the P95 request.

To measure P95 for model operations, enable histograms on the corresponding timer:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        gen_ai.client.operation: true
        gen_ai.chat.client.operation: true
~~~

PromQL example:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, gen_ai_system) (
    rate(gen_ai_client_operation_seconds_bucket{gen_ai_operation_name="chat"}[5m])
  )
)
~~~

To measure `ChatClient` P95, enable histograms on meter ID `gen_ai.chat.client.operation` as shown above. Corresponding query:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(gen_ai_chat_client_operation_seconds_bucket[5m])
  )
)
~~~

Display the two percentiles as separate panels.

Spring Boot does not emit histogram buckets by default for every timer; enable the appropriate config and verify `_bucket` series appear.

## 13. Token usage can also be double counted

Spring AI records token usage per model call. When a tool loop runs multiple model operations, each model round consumes its own input/output tokens.

The `gen_ai.client.token.usage` metric has token types:

- `input`: prompt tokens.
- `output`: completion tokens.
- `total`: sum of input and output.

When aggregating, pick **`input + output`** or **`total`**. Never sum all three because `total` already includes the other two.

Example:

| Token type | Count |
|---|---:|
| input | 12,000 |
| output | 2,000 |
| total | 14,000 |

Total usage is 14,000 tokens, not 28,000.

If the final `ChatResponse` of a tool loop already accumulated usage across multiple model rounds, never add that cumulative figure together with per-operation usage again. Pick one consistent data source for cost reporting.

A provider that omits token usage on an operation may not increment the counter. When comparing providers, flag missing usage rather than treating missing data as zero cost.

## 14. Avoid measuring the same code twice with a custom Timer

Spring AI already instruments `ChatClient`, advisors, models, and tools. Wrapping the exact same block in a custom `Timer` or `@Timed` creates another metric at a slightly different boundary.

Example:

~~~java
Timer.Sample sample = Timer.start(meterRegistry);

try {
    return chatClient.prompt()
        .user(question)
        .call()
        .content();
}
finally {
    sample.stop(
        Timer.builder("app.ai.chatclient.wrapper")
            .register(meterRegistry)
    );
}
~~~

Metric `app.ai.chatclient.wrapper` measures the service wrapper around `ChatClient`. That can be useful for measuring wrapper overhead, yet it wraps almost the entire `ChatClient` invocation.

If a dashboard sums:

- `app.ai.chatclient.wrapper`
- `spring.ai.chat.client`
- `spring.ai.advisor`
- `gen_ai.client.operation`

then the same execution is counted four times.

### 14.1. When is a custom Timer still useful?

A custom `Timer` adds value when measuring a distinct, meaningful boundary, such as:

- The full HTTP endpoint from request receipt to response serialization.
- Orchestration spanning retrieval, `ChatClient`, post-processing, and validation.
- A business operation running before/after `ChatClient`.
- Wait time for human approval or an external queue.

Name metrics to reflect their exact boundary. Document the metric as inclusive if it wraps child operations. Never name a service-wrapping `Timer` `model.duration`.

## 15. HTTP request, ChatClient, and model operation are three distinct layers

One HTTP request can perform substantial work before and after `ChatClient`:

~~~text
HTTP server request
  Authentication / authorization
  Input validation
  Application service
    ChatClient invocation
      Advisor chain
      ChatModel operations
      Tool executions
  Response mapping / serialization
HTTP response
~~~

Therefore:

- HTTP server duration typically includes `ChatClient` plus non-`ChatClient` steps.
- `ChatClient` duration includes the advisor chain and operations inside the invocation.
- Model duration measures only `ChatModel` operations.
- Tool duration measures only tool executions.

If HTTP P95 rises while `ChatClient` P95 stays flat, the cause likely sits outside `ChatClient`: authentication, queueing, validation, serialization, or middleware.

If `ChatClient` P95 rises while model P95 stays flat, investigate advisors, tools, retrieval, memory, and application overhead.

If model P95 rises, inspect the provider, model, token counts, throttling, network, and retry behavior.

## 16. Trace spans: use intervals and parent–child relationships

A trace represents the path of a logical operation across layers. Each span has:

- `TraceId`: trace identifier.
- `SpanId`: span identifier.
- `ParentSpanId`: immediate parent span.
- Start timestamp and end timestamp.
- Attributes, events, and status.

Spans in the same trace can nest or overlap. Parent–child relationships express causality, not disjoint time intervals.

Example:

~~~text
Trace T1
└─ ChatClient span (0–3200 ms)
   ├─ Session advisor (10–3150 ms)
   │  └─ ToolCallingAdvisor (500–3100 ms)
   │     ├─ ChatModel #1 (520–1220 ms)
   │     ├─ Tool #1 (1230–1530 ms)
   │     ├─ ChatModel #2 (1550–2150 ms)
   │     ├─ Tool #2 (2160–2560 ms)
   │     └─ ChatModel #3 (2580–3080 ms)
   └─ Post-processing advisor (3150–3180 ms)
~~~

When reading a trace:

1. Pick the root span or `ChatClient` span as the wall-clock anchor for your question.
2. Inspect child spans to identify concrete operations.
3. Use the timeline to spot overlaps and wait intervals.
4. Check which parent spans encompass which child spans.
5. Look for gaps between spans to uncover uninstrumented overhead.
6. Never sum durations across all spans in a trace.

If child spans are missing due to sampling, exporters, or context propagation, the trace may be incomplete. Never assume parent time with no child span is parent CPU time.

## 17. Do not add HTTP client spans onto ChatModel duration

Some providers have instrumentation at both the `ChatModel` layer and the HTTP client layer. For instance, one request may show:

~~~text
gen_ai.client.operation
└─ okhttp.requests
~~~

Here, the HTTP span measures transport inside the model operation. Adding `okhttp.requests` duration onto `gen_ai.client.operation` duration counts the provider request twice.

HTTP spans help analyze network/transport. `ChatModel` spans measure the Spring AI model-layer operation. Pick the metric fitting your question and understand provider-specific nesting.

Spring AI 2.1.0 also notes an exception for OpenAI streaming: the HTTP span is recorded, yet may not appear nested under the `ChatModel` span because the async SDK shifts execution to `ForkJoinPool.commonPool()`, losing observation context across that boundary. Hence, missing nesting does not necessarily mean the HTTP request did not belong to the model operation.

## 18. Advisor metrics can double count even without model/tool spans

An advisor chain can nest deeply:

~~~text
ChatClient
└─ Advisor A
   └─ Advisor B
      └─ Advisor C
         └─ ChatModel
~~~

If A, B, and C all emit `spring.ai.advisor` observations:

- A measures `A + B + C + ChatModel`.
- B measures `B + C + ChatModel`.
- C measures `C + ChatModel`.

The sum of `A + B + C` far exceeds wall-clock time. This inclusive behavior is intentional, showing how much downstream work each advisor covers.

When comparing which advisor takes the most time, remember advisor timers are inclusive. The outermost advisor naturally has a large duration because it covers more downstream steps. Never rank advisors by summing all of their durations.

To measure an advisor's self time, you need traces with complete child spans to subtract uncovered intervals, or explicit instrumentation around the internal logic of interest.

## 19. A dashboard should be organized into layers

Suggested dashboard layout:

| Dashboard section | Key metrics | Purpose |
|---|---|---|
| User experience | HTTP request latency, `ChatClient` latency, error rate | How long are users waiting? |
| Model provider | Model operation count, mean/P95, token usage, errors | Is the model slow, expensive, or failing? |
| Tool execution | Tool count, mean/P95, error rate per tool | Which tool is slow or failing? |
| Advisor | Advisor invocation count and inclusive duration | Which advisor runs often or wraps heavy work? |
| Retrieval | `VectorStore` operation count, mean/P95 | Is retrieval causing a bottleneck? |
| Efficiency | Model ops/`ChatClient`, tools/`ChatClient`, tokens/turn | How much work does one turn require? |
| Evaluation quality | Relevance, factuality, tool correctness, pass rate | Did optimizations hurt answer quality? |

Arrange panels in order from user experience down to technical root causes. Avoid building a "Total AI duration" panel by summing timers across all layers.

## 20. Comparing performance against evaluation quality

Suppose a new prompt version yields:

| Metric | Version A | Version B |
|---|---:|---:|
| Mean ChatClient latency | 2.4 s | 3.1 s |
| Mean model operations / ChatClient | 1.5 | 2.2 |
| Mean tool executions / ChatClient | 0.8 | 1.3 |
| Input tokens / case | 2,100 | 3,400 |
| Factuality pass rate | 91% | 96% |
| Tool correctness pass rate | 95% | 97% |

Illustrative numbers. Version B achieves higher quality, yet latency, model operations, tool executions, and tokens all increased.

You cannot conclude Version B is better or worse from a single metric. Examine:

- Is the quality improvement worth the added cost?
- Did model rounds increase due to tool loops, retries, or validation?
- Did tool executions rise because the model called needed tools or redundant ones?
- Did `ChatClient` latency rise while model latency stayed flat, or did both increase?
- Are specific requests hitting extreme tail latency?
- Were the dataset, judge model, rubric, and index held constant?

The goal is finding the right trade-off among quality, latency, and cost on the same evaluation-case unit.

## 21. Anti-double-counting checklist

Before publishing a dashboard or performance report:

- [ ] Does every metric have a clearly defined unit?
- [ ] Are HTTP requests, user turns, and `ChatClient` invocations distinguished?
- [ ] Are `ChatClient`, advisor, model, tool, and vector operations distinguished?
- [ ] Have inclusive-duration metrics been explicitly identified?
- [ ] Have you avoided adding `ChatClient` duration to advisor/model/tool durations?
- [ ] Have you avoided summing nested advisor durations?
- [ ] Have you avoided summing parallel span durations to estimate wall-clock time?
- [ ] Have you avoided treating `seconds_sum` as a single request's duration?
- [ ] Is mean calculated as delta/rate of sum divided by delta/rate of count?
- [ ] Have counts from different observations been kept separate instead of summed into a fake total?
- [ ] Is P95 computed independently per timer/histogram?
- [ ] Have you avoided subtracting `ChatClient` P95 and `ChatModel` P95?
- [ ] Does token usage sum `input + output` or use `total`, never all three?
- [ ] Have you avoided adding nested HTTP transport spans onto `ChatModel` spans?
- [ ] Do custom `Timer` or `@Timed` metrics have distinct boundaries and clear names?
- [ ] Have trace sampling and context propagation limits been accounted for?
- [ ] Does the dashboard show model/tool/advisor ratios over the same traffic scope?
- [ ] Is performance compared on the same dataset alongside factuality and relevance?

## 22. Self-check exercises

### Exercise 1 — ChatClient and advisor

A `ChatClient` invocation takes 2.8 seconds. Advisor A takes 2.7 seconds. Should you report total time as 5.5 seconds?

**Answer:** No. Advisor A is a nested span inside `ChatClient` and likely accounts for most of the `ChatClient` duration.

### Exercise 2 — Multiple model calls

One `ChatClient` invocation triggers three model operations. Which count reflects how many times the model was called?

**Answer:** `gen_ai.client.operation` count. The `ChatClient` count remains one invocation.

### Exercise 3 — Two parallel tools

Two tool spans run for 500 ms and 700 ms, starting at nearly the same time. Is batch wall-clock closer to 700 ms or 1,200 ms?

**Answer:** Closer to 700 ms if they truly run in parallel without extra overhead. Total cumulative operation duration is 1,200 ms.

### Exercise 4 — Timer sum

`gen_ai_client_operation_seconds_sum` increases by 120 seconds in one minute. Does this mean one request took 120 seconds?

**Answer:** No. That is the total duration across all model operations completed in that interval. Divide by count or inspect traces to see individual requests.

### Exercise 5 — P95 subtraction

`ChatClient` P95 is 4 seconds; `ChatModel` P95 is 1 second. Can you conclude P95 advisor/tool overhead is 3 seconds?

**Answer:** No. The two percentiles can come from different requests/operations. Inspect per-trace intervals and the critical path.

### Exercise 6 — Advisor count

An advisor sits after `ToolCallingAdvisor` and is called three times in a tool loop. By how much does the advisor count increment?

**Answer:** Three advisor invocations. It does not mean `ChatClient` count or user turn count increased by three.

### Exercise 7 — Token total

The provider reports input 8,000, output 1,000, and total 9,000. How many tokens should you count?

**Answer:** 9,000. Or sum `input + output = 9,000`. Never sum all three to 18,000.

### Exercise 8 — HTTP span nested in model span

An `okhttp.requests` span of 900 ms sits inside a `gen_ai.client.operation` span of 1,100 ms. Is total model/HTTP time 2,000 ms?

**Answer:** No. The HTTP span is part of the model operation in this example. Use HTTP spans to analyze transport, and model spans to measure the `ChatModel`-layer operation.

### Exercise 9 — Self time with overlap

Parent is 1,000 ms. Child A runs from 100 to 500 ms; Child B runs from 400 to 800 ms. What is the self time?

**Answer:** The union of child intervals has length 700 ms, so self time is 300 ms. Never compute `1,000 - 400 - 400`, which subtracts the `400–500` interval twice.

## 23. References

1. [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): boundaries of `ChatClient`, `Advisor`, `ChatModel`, and `Tool` observations; specifically that advisor duration includes inner advisors.
2. [Spring AI 2.1.0 — Observability, More Metrics Reference](https://docs.spring.io/spring-ai/reference/observability/index.html): stable Prometheus names for `ChatClient`, `ChatModel`, `VectorStore`, and token usage.
3. [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): `Timer` latency and event frequency measurement; total time, count, max, percentiles, and histograms.
4. [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): how `Observation` handlers create `Timer` meters, spans, and logs.
5. [OpenTelemetry — Traces Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/): span timing, parent–child relationships, causal links, and trace structure.
6. [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): recursive tool loop and advisor composition.
7. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): observation-to-meter handlers, per-meter histogram properties, and meter inspection endpoints.

*Metric names and PromQL in this lesson follow Spring AI 2.1.0 / metrics reference documentation. Final series names depend on your registry and version. Before deploying to production, verify actual metric exposition, sampling, histogram configuration, and provider-specific observations.*
