# Distinguishing Total Request Time from Model Call Time

## 1. Does a 2-second answer mean the model took 2 seconds?

Suppose a Spring AI policy assistant application receives the question: "How long do I have to request a refund?". The wall clock from when the server receives the HTTP request until the response finishes is **1,290 ms**, while the trace reports that a single ChatModel call took **800 ms**.

The 490 ms difference does not automatically mean "Spring AI is slow". That gap can include authorization checks, database queries, retrieval, prompt construction, response processing, JSON serialization, and writing data over HTTP. Conversely, a tool-calling flow with multiple model invocations causes the **sum of model spans** to exceed a single model span; if calls run in parallel, summing all spans can even **exceed the actual wall-clock time of the request**.

This lesson belongs to the **ChatClient and Advisors** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating Spring AI quality using datasets, relevance, fact checking, RAG/tool calling tests, and measuring metrics, traces, tokens, cost, and latency to analyze regressions across prompts, models, and pipelines.

**Learning objectives:**

1. Clearly define *request latency*, *ChatClient latency*, *ChatModel latency*, *provider HTTP latency*, and *time to first chunk*.
2. Correctly read Spring AI observations and understand why nested durations cannot be summed.
3. Add measurements at the HTTP/service boundary and reconcile them with ChatClient, advisor, model, vector store, and tool spans.
4. Analyze call and stream durations, including subscription, buffering, cancellation, and partial responses.
5. Measure P95/P99, compare across versions, and correlate quality/cost without misattributing root causes.

> Observation names reference **Spring AI 2.1.0** documentation, while Prometheus time series names depend on registry, version, and configuration. The timing examples are hypothetical numbers for learning analysis, not Spring AI benchmarks.

## 2. Define measurement boundaries before reading numbers

"Latency" is only meaningful when both **start** and **end** milestones are defined. In a web application that calls a model, there are typically these clocks:

| Measurement | Start point | End point | What does it include? |
|---|---|---|---|
| **Client-observed latency** | Browser/client sends the request | Client receives the complete response | Round-trip network, proxies, server, and download |
| **HTTP server request duration** | HTTP server begins handling the request | Server finishes the response lifecycle per instrumentation | Routing, auth, application logic, server response write/completion |
| **Application service latency** | Entering the service method | Exiting the method | Measured logic inside the service, possibly including ChatClient |
| **ChatClient invocation duration** | Spring AI starts executing the `ChatClient` terminal operation | ChatClient invocation/stream ends per implementation | Advisor chain, model calls, client-side processing |
| **Advisor duration** | Advisor starts | Advisor returns result/finishes stream | Advisor time **and inner steps** |
| **ChatModel operation duration** | `ChatModel.call/stream` operation begins | Model operation completes per instrumentation | One turn's model/provider path, possibly including network |
| **Provider HTTP duration** | HTTP client actually sends/receives provider request | HTTP exchange finishes per SDK/instrumentation | Network, provider wait, transfer, and some HTTP-layer handling |
| **Time to first chunk** | Stream subscription time | First chunk arrives at the measuring subscriber | Preprocessing, possibly retrieval, and waiting for model to emit data |
| **Full stream duration** | Subscribe | Complete/error/cancel | Entire stream lifecycle measured on the caller side |

**Do not conflate measurements:** model latency is **not** just "GPU token computation time"; it can include provider queueing, network, and adapter/SDK overhead. HTTP server duration is **not** necessarily the time the user sees content on screen because of network, proxy, and browser buffering.

### 2.1. Spring AI and Micrometer boundaries

According to Spring AI 2.1.0:

- `spring.ai.chat.client`: observation for `ChatClient.call()/stream()` operations.
- `spring.ai.advisor`: observation per advisor, **including the time of inner advisors**.
- `gen_ai.client.operation`: observation for a `ChatModel` call; also used by other model types with appropriate operation labels.
- `db.vector.client.operation`: observation for vector store operations.
- `spring.ai.tool`: observation for tool execution.
- `gen_ai.client.token.usage`: token counter when the provider supports usage reporting.

This nesting relationship is precisely what creates the difference between **wall-clock duration** and the **sum of span durations**.

### 2.2. Terms that should not be used interchangeably

- Endpoint *response time*: may include the entire HTTP exchange.
- *Generation latency*: time to produce a response; clarify whether it means the model call or the whole RAG pipeline.
- *Inference latency*: sometimes refers strictly to provider-side server time, though callers typically **lack a separate measurement** for that internal processing.
- *Time to first token (TTFT)*: defined by the provider; the **first chunk** of a `Flux<String>` is not necessarily a single token.
- *Throughput*: requests or tokens per second; not the latency of a single request.

## 3. Timeline example of a synchronous request

Assume an HTTP request proceeds through sequential steps:

| Milestone | Event | Clock |
|---|---|---:|
| t=0 | HTTP server starts receiving/processing | 0 ms |
| t=80 | Auth + input validation done, ChatClient starts | 80 ms |
| t=330 | RAG document retrieval finishes | 330 ms |
| t=370 | Prompt/context assembly finishes | 370 ms |
| t=1,170 | One ChatModel call finishes | 1,170 ms |
| t=1,200 | ChatClient post-processing finishes | 1,200 ms |
| t=1,290 | HTTP server completes response | 1,290 ms |

Therefore, **for this specific sequential example**:

```text
HTTP server request duration  = 1290 ms
ChatClient duration           = 1200 - 80   = 1120 ms
Model operation duration      = 1170 - 370  = 800 ms
Retrieval duration            = 330 - 80    = 250 ms
Prompt assembly duration      = 370 - 330   = 40 ms
Postprocess in ChatClient     = 1200 - 1170 = 30 ms
Pre-ChatClient application    = 80 ms
Post-ChatClient HTTP handling = 90 ms
```

Valid breakdown in the **non-overlapping** case:

\[
T_{\text{server}}=80+250+40+800+30+90=1290\ \text{ms}
\]

And:

\[
T_{\text{server}}-T_{\text{model}}=490\ \text{ms}
\]

The 490 ms difference **does not** mean "ChatClient overhead = 490 ms": it includes retrieval, authentication, and steps outside ChatClient. To conclude which time is true overhead, you must know where each span sits.

### 3.1. Quick waterfall reading

```mermaid
flowchart LR
    HTTP["HTTP 1290 ms"] --> AUTH["Auth/Input 80"]
    AUTH --> RAG["Retrieval 250"]
    RAG --> PROMPT["Prompt 40"]
    PROMPT --> MODEL["ChatModel 800"]
    MODEL --> POST["ChatClient postprocess 30"]
    POST --> WRITE["HTTP write/finish 90"]
```

This diagram shows a **hypothetical sequential chain**, not a guarantee that Spring AI always executes in that exact order. An application may use caching, tool loops, fallbacks, or parallel branches.

## 4. Nested spans: why must you never sum every timer?

A Spring AI trace may have this structure:

```text
HTTP server request                          1290 ms
└─ ChatClient                                1120 ms
   └─ MemoryAdvisor                          1100 ms
      └─ RetrievalAdvisor                    1070 ms
         ├─ VectorStore query                 250 ms
         ├─ Prompt/context assembly            20 ms
         └─ ChatModel operation               800 ms
```

Here, `MemoryAdvisor=1100 ms` can **encompass** the entire `RetrievalAdvisor=1070 ms` along with the inner model and vector store spans. Summing them:

```text
1120 + 1100 + 1070 + 250 + 20 + 800
= 4360 ms   // WRONG if treated as request latency
```

counts the same time intervals multiple times.

**Rules for reading traces:**

1. A parent span indicates the *elapsed wall time* of the covered segment.
2. Child spans show what activities occurred **inside** the parent span.
3. To find the parent span's own work, use **exclusive/self time** if your backend supports it, or inspect intervals not occupied by child spans.
4. Child spans may execute **in parallel**, so they cannot always be subtracted directly from total duration.
5. If spans are missing due to sampling, context propagation, or missing instrumentation, do not assume the gap is CPU overhead.

### 4.1. Model time can sit inside an advisor

A RAG advisor typically fetches documents and then invokes the next chain so the model can generate an answer. Consequently, advisor duration **includes** model time if it wraps the next call. Looking only at these two timers:

```text
RagAdvisor = 1250 ms
ChatModel  = 900 ms
```

is not enough to claim retrieval itself took 350 ms. Those 350 ms can also include prompt/response handling, other advisors, internal networking, queueing, or uninstrumented work.

To know how long retrieval took, inspect `db.vector.client.operation` or a custom retrieval timer.

## 5. Parallel execution and the critical path

Many pipelines run vector store search and keyword search in parallel. Suppose:

```text
t0         ────────────── 0 ms
Vector     [300 ms]
Keyword    [220 ms]
Merge+rank              [50 ms]
Model                       [700 ms]
```

If both retrieval branches start simultaneously and the model only begins once both finish, the ideal duration of the parallel retrieval stage is close to:

\[
\max(300,220)=300\text{ ms}
\]

not `300 + 220 = 520 ms`.

If you sum the spans and use that sum as latency, you **double-count** 220 ms. Time on the **critical path** determines when the result returns; for branches that must all finish before the model, the critical path runs through the slowest branch.

Conversely, if a pipeline calls the model twice **sequentially**, the two model durations contribute additively to total wall time. Your conclusion depends on **temporal relationships in the trace**, not on span names.

### 5.1. A misleading "non-model time" figure

For a request where the model is invoked only once and sits entirely inside the total span, you can compute:

\[
T_{\text{outside-model}}=T_{\text{request}}-T_{\text{model}}
\]

This represents **the wall time outside that specific model span**, not the sum of independent step durations. The formula **does not automatically generalize** to `T_total - sum(all model spans)` when there are concurrent model calls, overlaps, retries, or tool loops.

When an exact breakdown is required, extract intervals along the timeline using `startTime/endTime` and group them by parent–child relationships.

## 6. Call vs. stream: which time definition fits?

`ChatClient.call()` is normally used to retrieve the **full result**, while `ChatClient.stream()` returns a `Flux` to consume progressively.

| Indicator | Call | Stream |
|---|---|---|
| Time to complete answer | Primary measurement | Measured from subscribe to complete |
| Time to first chunk | No separate chunk in call API | Measured from subscribe to first `onNext` |
| Mid-flight cancellation state | Usually at HTTP/client layer | Must distinguish `CANCEL` from `ON_COMPLETE` |
| Chunk count | Not applicable | Used for ops, **not token count** |
| Answer quality | Evaluate full output | Evaluate full output once stream completes |
| Trace preservation | Usually synchronous path | Requires care with reactive context and async SDKs |

Example of two turns both generating 150 tokens:

```text
call:
  full answer:   2.3 s

stream:
  first chunk:   0.35 s
  full response: 2.8 s
```

To the user, stream can **feel faster** because output appears sooner, even though **total completion takes longer** in this example. Therefore, do not conclude "stream is faster" by comparing `firstChunk` against `call full response` — those are two measurements with different boundaries.

### 6.1. Note on execution timing

Spring AI describes `call()` as selecting the synchronous branch; actual response retrieval happens in terminal methods such as `content()` or `chatResponse()`.

```java
// Do not measure around .call() and claim you measured inference.
var callSpec = chatClient.prompt()
    .user("Refund deadline?")
    .call();

// Actual execution is triggered when calling:
String answer = callSpec.content();
```

For streaming:

```java
Flux<String> parts = chatClient.prompt()
    .user("Refund deadline?")
    .stream()
    .content();

// The Flux is consumed when a subscriber subscribes.
```

Do not treat the moment **a Flux is created** as proof that the model has started; in standard reactive execution, timing from `subscription` reflects the concrete consumption lifecycle more accurately.

### 6.2. When streaming is interrupted

If the client cancels after the fifth chunk:

- There is no complete answer to feed directly into factuality evaluation as a full answer.
- The timer must classify the outcome as **cancel**, not merge it into complete.
- Provider token usage may be missing for cancelled turns.
- The model or SDK may continue running briefly after the client disconnects; measure and verify exact behavior per implementation.
- A successful time-to-first-chunk does not prove the full user experience succeeded.

## 7. How total HTTP time and ChatClient time differ

In a Spring Boot application, the HTTP server has its own observation (by convention named `http.server.requests` or `http.server.request.duration`). This boundary is closer to **server-side request handling time** than the ChatClient timer.

Example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PolicyController {

    private final ChatClient chatClient;

    public PolicyController(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @GetMapping("/api/policy")
    public String policy(@RequestParam String question) {
        // HTTP server observation already wraps the route/handler layer
        // when instrumentation is configured.
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

Using the auto-configured `ChatClient.Builder` preserves customizers and observability applied by Spring Boot. Creating a builder manually without `ObservationRegistry` or customizers may cause expected spans to disappear.

**Different measurement scopes:**

- HTTP server duration measures the request lifecycle at the server layer.
- ChatClient duration wraps only the ChatClient operation.
- ChatModel duration covers one or more model turns.
- Client-observed duration also includes network, proxies, and how the client reads data.

For streaming responses, the HTTP completion boundary depends on how the framework and transport manage the publisher. Verify the actual end timestamp with your instrumentation rather than assuming it ends when the controller returns `Flux`.

## 8. Measuring service latency with Micrometer, without pretending it is HTTP latency

If you want a business-layer timer for *processing a request in the service*, add a dedicated measurement:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class PolicyAnswerService {

    private final ChatClient chatClient;
    private final MeterRegistry meterRegistry;

    public PolicyAnswerService(
            ChatClient.Builder builder,
            MeterRegistry meterRegistry) {

        this.chatClient = builder.build();
        this.meterRegistry = meterRegistry;
    }

    public String answer(String question) {
        Timer.Sample sample = Timer.start(meterRegistry);

        try {
            return chatClient.prompt()
                .user(question)
                .call()
                .content();
        }
        finally {
            sample.stop(Timer.builder("app.ai.policy.answer")
                .description("Service processing duration")
                .tag("mode", "call")
                .register(meterRegistry));
        }
    }
}
```

`app.ai.policy.answer` is a **custom metric**. Because the Timer starts **upon entering the service**, it can include the ChatClient call and other method logic, but it **does not measure** routing, authentication in controller filters, network, or browser rendering outside the service.

Do not label it "total HTTP latency" on dashboards. Name it accurately for its scope, such as `service duration`, and rely on HTTP server observations to measure the full server-side request.

### 8.1. Do not use arbitrary exceptions as labels

The example above stops the timer in `finally` even when the model call throws an exception, yet does not record the outcome itself. If you need to distinguish success vs. error, use a tag with a **finite set of values** or a standard observation carrying the exception; never place `exception.getMessage()`, question text, or responses into metric labels.

You can separate success/error in a controlled way:

```java
String outcome = "success";
Timer.Sample sample = Timer.start(registry);

try {
    return performCall();
}
catch (RuntimeException exception) {
    outcome = "error";
    throw exception;
}
finally {
    sample.stop(Timer.builder("app.ai.service.duration")
        .tag("outcome", outcome)
        .register(registry));
}
```

This is an **illustrative snippet inside a method where `registry` and `performCall()` are defined**, not a standalone class. The finite `success/error` tags allow comparison without creating millions of series.

## 9. Consistently measuring first chunk and total stream duration

For streaming, use `Flux.defer(...)` so each subscription gets its own timer. The pattern below records first-chunk and total-duration:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class StreamingPolicyService {

    private final ChatClient chatClient;
    private final MeterRegistry meters;

    public StreamingPolicyService(
            ChatClient.Builder builder, MeterRegistry meters) {
        this.chatClient = builder.build();
        this.meters = meters;
    }

    public Flux<String> streamAnswer(String question) {
        return Flux.defer(() -> {
            long subscriptionStart = System.nanoTime();
            AtomicBoolean firstChunkSeen = new AtomicBoolean();

            return chatClient.prompt()
                .user(question)
                .stream()
                .content()
                .doOnNext(chunk -> {
                    if (firstChunkSeen.compareAndSet(false, true)) {
                        Timer.builder("app.ai.stream.first.chunk")
                            .description("Time to first emitted chunk")
                            .register(meters)
                            .record(
                                System.nanoTime() - subscriptionStart,
                                TimeUnit.NANOSECONDS);
                    }
                })
                .doFinally(signal -> {
                    String outcome = switch (signal) {
                        case ON_COMPLETE -> "complete";
                        case ON_ERROR -> "error";
                        case CANCEL -> "cancel";
                        default -> "other";
                    };

                    Timer.builder("app.ai.stream.total")
                        .tag("outcome", outcome)
                        .register(meters)
                        .record(
                            System.nanoTime() - subscriptionStart,
                            TimeUnit.NANOSECONDS);
                });
        });
    }
}
```

**How to interpret this:**

- `Flux.defer` guarantees an independent start timestamp and first-chunk flag for **each subscription**.
- `doOnNext` measures when the first chunk reaches the consumer in this pipeline; it **does not measure** when the first byte reaches the browser.
- `doFinally` records duration on complete/error/cancel; if cancelled before any chunk arrives, only the `total` timer is recorded.
- A `chunk` does not necessarily equal one token.
- Measuring from subscription may include retrieval/advisor/model setup; do not call it "model TTFT" unless measured from when the actual model request starts.
- A stream subscribed to multiple times by subscribers can trigger multiple invocations; control this at the endpoint.

To measure *request-to-first-chunk* from when the HTTP server receives the request, you need a timestamp captured outside the Flux (propagated via an appropriate reactive context) or end-to-end pipeline tracing. Never take a measurement inside `Flux.defer` and label it "HTTP time to first byte" if authentication and routing ran before subscription.

### 9.1. Return Flux to the framework; do not subscribe manually in the controller

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
class PolicyStreamController {

    private final StreamingPolicyService service;

    PolicyStreamController(StreamingPolicyService service) {
        this.service = service;
    }

    @GetMapping(
        value = "/api/policy/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    Flux<String> stream(@RequestParam String question) {
        return service.streamAnswer(question);
    }
}
```

The framework manages subscription and response writing. In production, configure security, timeouts, request size limits, and resource policies. **Do not** call `.block()` on a server reactive thread to wait for the full body and claim the endpoint streams to the browser.

## 10. One trace with multiple model calls: tools, retries, and fallbacks

A single user request can go through:

```text
ChatClient (total 2,450 ms)
├─ ChatModel#1: 600 ms  → requests tool call
├─ Tool lookupOrder: 400 ms
├─ ChatModel#2: 700 ms  → answers user
└─ Remaining time: advisor/prompt/postprocess/network
```

Here, **two model operations** occur inside one ChatClient task. If the system reports "model time = 700 ms" by only inspecting the last call, it misses the 600 ms from the first round. If it reports "generation = 1,300 ms" by summing the two sequential model spans, that represents total model time on the execution path, though you still need to check for overlaps and other time before decomposing the total.

Special scenarios:

- **Tool loop:** model call count can exceed one, and tool execution in between can take substantial time.
- **Provider retries:** one request may trigger multiple HTTP attempts; the model/provider observation may wrap multiple attempts or emit one per attempt depending on the SDK.
- **Model fallback:** model A fails and switches to model B; looking only at B's successful span ignores the time wasted on A's failure.
- **Cache hit:** an advisor may answer without calling the model; ChatClient duration can still be non-zero with no model span.
- **Query rewrite:** the pipeline may call an LLM to rewrite the query before the main response model call.
- **Parallel calls:** the sum of model durations across parallel branches can exceed wall time.

Do not assume the number of `ChatClient` observations always equals the number of `gen_ai.client.operation` spans with `gen_ai.operation.name=chat`.

## 11. Measuring in Spring AI using official observations

Spring AI 2.1.0 documentation publishes these observation names:

| Original name | Layer | Meaning of duration |
|---|---|---|
| `spring.ai.chat.client` | ChatClient | Client synchronous/streaming operation, including advisors |
| `spring.ai.advisor` | Advisor | Advisor execution, including inner advisors |
| `gen_ai.client.operation` | ChatModel and some other models | Single model invocation per instrumented operation |
| `db.vector.client.operation` | VectorStore | Query/add/upsert/delete depending on operation |
| `spring.ai.tool` | Tool execution | Execution duration of a single tool |

To distinguish call vs. stream, `spring.ai.chat.client` has the low-cardinality label `spring.ai.chat.client.stream` with value `true/false`. For model observations, `gen_ai.operation.name` can be `chat` or another model operation name.

### 11.1. Querying metrics according to the actual exporter

Observation names **do not always match** exported series names. For example, in Prometheus, a timer produces `_seconds_sum`, `_seconds_count`, `_seconds_max`, and possibly active timer series. Spring AI 2.1 branch metrics docs list prefixes such as:

```text
spring_ai_chat_client_seconds_sum
spring_ai_chat_client_seconds_count

spring_ai_advisor_seconds_sum
spring_ai_advisor_seconds_count

gen_ai_client_operation_seconds_sum
gen_ai_client_operation_seconds_count

db_vector_client_operation_seconds_sum
db_vector_client_operation_seconds_count
```

These series are **example Prometheus backend names**, dependent on Spring AI/Micrometer versions and naming conventions. When building dashboards, inspect `/actuator/metrics`, `/actuator/prometheus`, and your actual backend; never paste queries without verifying that the names and labels exist.

### 11.2. Computing mean latency from a timer

When a system provides both total duration and completed count series, you can compute the average over a window:

\[
\operatorname{meanLatency}=
\frac{\Delta(\text{duration sum})}{\Delta(\text{duration count})}
\]

Example PromQL illustrating mean model latency for a chat model, filtering on verified series:

```promql
sum(rate(gen_ai_client_operation_seconds_sum{gen_ai_operation_name="chat"}[5m]))
/
sum(rate(gen_ai_client_operation_seconds_count{gen_ai_operation_name="chat"}[5m]))
```

The result is in **seconds per call**, not total time across all calls. Watch for zero denominators when no data is present, label conditions, and exporter errors.

To measure mean ChatClient latency over the same window:

```promql
sum(rate(spring_ai_chat_client_seconds_sum[5m]))
/
sum(rate(spring_ai_chat_client_seconds_count[5m]))
```

**Do not simply subtract two means and call it "mean non-model time"** unless the two call sets match one-to-one: one ChatClient call may trigger 0, 1, or multiple model calls, and timeouts or caches can alter the denominator. To decompose latency per request, use traces or data correlated by run ID.

## 12. P95/P99: never subtract percentiles to find remaining time

A common mistake:

```text
P95(request) = 3.2 s
P95(model)   = 2.0 s

"Therefore P95 of retrieval + application overhead = 1.2 s"
```

This conclusion is **statistically invalid**. Percentiles are nonlinear functions:

\[
P_{95}(T_{\text{request}}-T_{\text{model}})
\ne P_{95}(T_{\text{request}})-P_{95}(T_{\text{model}})
\]

in general. The two P95 values can come from **completely different requests**, and taking their difference reveals nothing about the distribution of the remainder.

**Correct approach:**

1. For each run with complete trace data, compute the exact interval for the boundary under study (for example, request wall time outside a single model span).
2. Only then compute P95/P99 over the **distribution of properly defined per-run values**.
3. With parallel model calls, calculate along the timeline/critical path rather than summing span durations.
4. Report sample size, endpoint/model/prompt grouping, and error/cancel handling policy.

### 12.1. Histograms and tail latency

P95 in Prometheus normally requires **histogram buckets**; it cannot be computed accurately from `_sum` and `_count` alone. Spring Boot/Micrometer can configure percentile histograms for timers.

Example using a confirmed meter name:

```properties
management.metrics.distribution.percentiles-histogram.gen_ai.client.operation=true
```

Once `_bucket` series exist, example PromQL:

```promql
histogram_quantile(
  0.95,
  sum by (le, gen_ai_system) (
    rate(gen_ai_client_operation_seconds_bucket{
      gen_ai_operation_name="chat"
    }[5m])
  )
)
```

This calculates P95 **over recorded model operations**, not P95 of the entire HTTP request. Verify series names in your current registry and avoid calculating percentiles on tiny sample counts. In production, histograms carry storage and cardinality costs that must be managed.

## 13. Why is ChatModel duration not purely "token compute time"?

A single `ChatModel` turn can include:

- Converting `Prompt` and model options into the provider request.
- Queueing or client/provider rate-limit waiting.
- Opening/maintaining connections and transmitting input to the provider.
- Provider processing and token generation time.
- Streaming or transferring response data back to the client.
- Parsing, structural conversion, and attaching metadata.

Depending on the SDK, provider, and instrumentation limits, some parts may sit in the model span, an HTTP child span, or another span. Therefore:

**Caller-side ChatModel latency ≠ pure GPU processing time.**

If a provider exposes extra server metrics like queue time or server processing time, you can combine them with client-side spans. Never infer internal numbers solely from Spring AI client measurements without that data source.

### 13.1. Provider HTTP spans and streaming pitfalls

Spring AI 2.1.0 documentation notes that OpenAI and Anthropic emit HTTP observations such as `okhttp.requests`. For OpenAI streaming in the documented branch, HTTP spans are recorded but **may not nest under the chat-model span** because the SDK executes asynchronously across a thread pool that does not preserve observation context. On other call paths, trace relationships can differ.

Accordingly, a trace missing a parent–child link does not prove no HTTP request happened or that ChatModel did not run. When analyzing different providers, check SDK version, sampling, and context propagation capabilities. Do not generalize one model's trace shape to all models.

## 14. Diagnosing by symptom

| Symptom | What to check first | What NOT to conclude immediately |
|---|---|---|
| Slow HTTP request, fast model span | Routing/auth, retrieval, postprocess, network, tools | "Model is slow" |
| Slow ChatClient, fast model | Advisor spans, vector store, tool loops, queueing | "ChatClient has high overhead" |
| Single slow model span | Provider latency, HTTP span, input/output tokens, retries | "Spring AI CPU is busy" |
| Fast TTFC, slow full stream | Long output, provider streaming speed, buffering, client read | "User always sees fast completion" |
| More model spans than ChatClient spans | Tool loops, rewrites, fallbacks, retries, direct model calls | "Instrumentation is broken" |
| Advisor timer equals ChatClient duration | Advisor wraps model/inner advisors | "Advisor spent all that time itself" |
| Many cancellations | Client disconnects, proxy timeouts, user stops | "Provider failed" |
| Slow HTTP with no ChatClient span | Cache, request blocked before model, missing instrumentation | "No AI logic ran" |

### 14.1. Investigation priority by flow

1. Identify the specific run via `runId` or trace ID.
2. Check HTTP server request duration and response status.
3. Open the ChatClient span, check start/end timestamps and stream flag.
4. Inspect model spans: turn count, durations, and errors.
5. Open advisor, vector store, and tool spans to trace the critical path.
6. Cross-check token usage, prompt/model version, and context size.
7. If needed, inspect provider HTTP spans/SDK telemetry.
8. Only then decide whether to optimize retrieval, prompts, models, tools, or the web tier.

## 15. Connecting latency with evaluation quality

The goal of **SPRING_AI_EVALUATION_OBSERVABILITY** is not merely to be faster, but to be faster **while still meeting quality requirements**.

Example:

| Pipeline | Relevance pass rate | Fact checking pass rate | HTTP P95 | Model P95 | Estimated cost/turn |
|---|---:|---:|---:|---:|---:|
| RAG v1 | 92% | 90% | 2.8 s | 1.6 s | $0.004 |
| RAG v2 | 93% | 84% | 2.1 s | 1.4 s | $0.003 |

These numbers are illustrative. RAG v2 is faster, yet it may have trimmed context too aggressively or retrieved wrong sources, causing fact checking to drop. An optimization decision based purely on latency can make the product less trustworthy.

**For a valid comparison:**

- Use the same dataset and sampling policy.
- Record prompt, generation model, retriever/index, advisor configuration, judge model, and rubric version.
- Report pass rate **per criterion** alongside coverage and judge errors.
- Separate generation time from judge time: judges usually run **after or outside** live user serving.
- For streaming, group by complete/error/cancel; do not score partial outputs as full answers unless using a dedicated rubric.

### 15.1. Do not use EvaluationResponse as a timer

`EvaluationResponse.getScore()` represents the evaluator's score, **not a duration**. A `FactCheckingEvaluator` score cannot substitute for ChatModel token/latency metrics.

To diagnose regressions, store quality verdicts in dataset reports and link them to traces, metrics, and costs via the run ID; avoid turning questions or unique trace IDs into metric labels.

## 16. Tokens and cost: related to latency, not equal to latency

Model token usage can help explain why a turn took longer:

- Longer prompts from many RAG documents or memory increase input tokens.
- Longer answers increase output tokens and full stream duration.
- Multi-round tool loops increase model call counts and total cost.
- Prompt caching or output streaming can change the token–latency relationship.

Spring AI provides `gen_ai.client.token.usage` when the provider reports usage. The Prometheus series name is typically `gen_ai_client_token_usage_total`, with tag `gen_ai_token_type=input/output/total`.

**Do not sum** `input + output + total` because `total` already represents the aggregate. If a provider omits usage on a turn, the counter may not increment; do not infer the turn was free or used zero tokens.

Cost estimation requires a versioned pricing table:

\[
\text{Cost}=
N_{\text{input}}\times p_{\text{input}}+
N_{\text{output}}\times p_{\text{output}}+
\text{retrieval/tool/embedding fees if any}
\]

In mid-stream cancellation runs, usage may be missing; record `usageCompleteness` and distinguish **estimated** cost from provider billing.

## 17. Testing measurement boundaries and numbers

### 17.1. Unit test for a custom timer

You can test timers without a real model using `SimpleMeterRegistry` and simulated logic:

```java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ServiceTimerTest {

    @Test
    void recordsOneServiceOperation() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            Timer.Sample sample = Timer.start(registry);

            try {
                // Simulate service logic without calling a model.
                String result = "30 days";
                assertEquals("30 days", result);
            }
            finally {
                sample.stop(Timer.builder("app.ai.service.duration")
                    .tag("outcome", "success")
                    .register(registry));
            }

            Timer timer = registry.find("app.ai.service.duration")
                .tag("outcome", "success")
                .timer();

            assertTrue(timer != null);
            assertEquals(1L, timer.count());
        }
    }
}
```

This test only proves a custom metric records one call; **it does not verify Spring AI metric names**. For ChatClient or advisor observations, you need actual instrumentation and an `ObservationRegistry`/handler or an appropriate Spring Boot Test setup.

### 17.2. Integration tests need both call and stream

An integration scenario:

1. Enable Actuator, a metrics registry, and an appropriate tracing bridge.
2. Send an HTTP request using `call().content()`, and wait for completion.
3. Verify the HTTP server observation, ChatClient stream flag `false`, and model operation when the provider is instrumented.
4. Send a `stream().content()` request, subscribe, receive at least one chunk, and await completion.
5. Verify ChatClient stream flag `true`, custom time-to-first-chunk, and total duration.
6. Send another request and cancel the subscriber, confirming the cancel branch is counted separately.
7. Add RAG and tool calling; inspect model/vector/tool spans to identify the critical path.
8. Compare timers on identical inputs and ensure nested timers are not summed.
9. Verify sampling and access controls on traces, metrics, and logs.

Tests against real models consume tokens, vary in latency with provider load, and are non-deterministic. Separate deterministic unit tests from costly integration/dataset evaluations.

### 17.3. Testing error cases

Simulate these scenarios:

- Model timeout or quota exceeded.
- Vector store unavailable.
- Tool invocation failure followed by fallback.
- Stream cancelled after the first chunk or before the first chunk.
- Advisor serving from cache without calling the model.
- Missing model span due to disabled instrumentation.

When a step fails, verify that **the timer stopped, the status was tagged accurately, and reports do not record partial responses as successes**.

## 18. Operational checklist and common pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Calling ChatModel duration "HTTP request latency" | Ignores retrieval, auth, serialization | Measure at the exact server/client boundary |
| Summing ChatClient + advisor + model durations | Double-counts nested spans | Use trace waterfall/critical path |
| Subtracting P95 request minus P95 model | Statistically invalid | Compute per-run difference first, then take P95 |
| Measuring around `.call()` before terminal method | Measures spec construction instead | Measure around `.content()` or `.chatResponse()` |
| Starting stream timer when creating Flux | Does not measure from subscription | Use `Flux.defer()` or appropriate lifecycle hooks |
| Treating first chunk as first token | Misreports TTFT | Label clearly as time-to-first-chunk |
| Scoring partial responses as full output | Corrupts relevance/factuality metrics | Tag partial/cancel/error |
| Assuming model call count = HTTP request count | Misses tool loops/caches/retries | Count and correlate model operations separately |
| Mixing judge errors with generation errors | Misattributes cost and latency | Separate evaluation spans |
| Putting full prompts or run IDs in metric labels | High cardinality and data leakage | Use finite tags; keep details in traces/reports |
| Asking Prometheus for P95 without histograms | No buckets to compute quantiles | Enable appropriate histograms and verify series |
| Reading metrics before a stream finishes | Misses completed operation counts | Await terminal signal or inspect active timers |
| Summing input/output/total tokens together | Double-counts tokens | Pick either total or input+output |

Checklist before concluding a model/prompt is "slower":

- [ ] Defined start and end milestones for each measurement?
- [ ] Confirmed exact Spring AI/Boot/Micrometer/provider versions?
- [ ] Checked parent–child traces and parallel execution cases?
- [ ] Separated model call counts, retrieval, tools, caches, and retries?
- [ ] Grouped synchronous/stream and complete/error/cancel outcomes?
- [ ] Collected sufficient samples for P95 and handled percentiles properly?
- [ ] Recorded model, prompt, pipeline/index, dataset, and judge versions?
- [ ] Reported quality pass rate, coverage, latency, and cost together?
- [ ] Protected prompt, response, context, and log contents?

## 19. Self-check exercises

**Question 1.** HTTP server duration is 1,800 ms, and a single model span is 1,100 ms. Can you conclude retrieval took 700 ms?

**Answer:** No. The difference also includes auth, preprocessing, advisors, tools, serialization, and non-model steps. You need retrieval/vector store traces.

**Question 2.** ChatClient is 2,100 ms, Advisor A is 2,050 ms, Advisor B is 2,000 ms, and ChatModel is 1,400 ms. Did the request take 7,550 ms?

**Answer:** No. Spans may be nested; summing them double-counts child durations inside parent spans.

**Question 3.** A request calls two models in parallel, each taking 900 ms. What is the minimum wall time for the parallel branch alone if both start together and both must finish?

**Answer:** Around 900 ms, plus other processing overhead. It is not 1,800 ms just because the sum of the two model spans equals 1,800 ms.

**Question 4.** Streaming has a first chunk at 200 ms and completes at 3 seconds. Call completes at 2.5 seconds. Which mode is "faster"?

**Answer:** Stream delivers initial content sooner; call completes sooner in this example. Specify the exact metric when comparing.

**Question 5.** HTTP P95 latency is 2.8 s; model P95 is 1.9 s. Can you deduce that P95 non-model time is 0.9 s?

**Answer:** No. Those P95 values may come from different requests; you must compute the difference per request using valid span calculations before taking the percentile.

**Question 6.** Why might a RAG request have a ChatClient span but no ChatModel span?

**Answer:** Possible cache/short-circuit, an error before the model, missing instrumentation, trace sampling, or lost context. Do not assume the model wasn't called without checking execution flow and logs.

**Question 7.** After changing a prompt, model duration drops 15%, but fact checking pass rate drops 12 percentage points. Can you claim the new version is better?

**Answer:** No. Evaluate the trade-off against business criteria using a reliable dataset, the same judge/rubric, and a comparison of retrieval context, tokens, cost, and latency.

## 20. Summary and references

**Total request time** measures the journey from a defined user/server boundary until the response completes, whereas **model call time** measures only one or more internal model/provider operations. `ChatClient` and advisor spans can wrap retrieval, tools, and model calls; **never sum nested span durations**, and never subtract two P95s to derive the P95 of the remainder.

For streaming, distinguish **first chunk**, **full completion**, and **cancel/error**. Combining per-run traces, histogram metrics, token usage, cost, and dataset quality evaluations reveals whether a new prompt/model/pipeline truly improves the system or merely shifts work to another stage.

**Official references:**

1. [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/): `spring.ai.chat.client`, `spring.ai.advisor`, `gen_ai.client.operation`, tool, vector, and token usage.
2. [Spring AI 2.1 — Metrics Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): timer nesting, Prometheus names, `_sum/_count/_bucket`, histograms, and token counters. Snapshot URL should be cross-checked against your running version.
3. [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): semantics of `call()`, `stream()`, and terminal operations.
4. [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): advisor lifecycle, chain order, and relationship with ChatModel.
5. [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): HTTP server observations in Servlet/WebFlux.
6. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): timers, histograms, and exporting metrics.
7. [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer tracing bridges, sampling, and trace exporters.
8. [Spring AI — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html) and [Anthropic Chat](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html): HTTP-layer observations and streaming context notes.

*Diagrams, calculations, and custom `app.ai.*` metrics in this lesson are teaching examples. For production analysis, verify measurement boundaries, exporters, and provider/version behavior before using numbers in performance or quality decisions.*
