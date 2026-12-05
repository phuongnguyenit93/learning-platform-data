# Model Observability: Instrumentation Differences Between call, stream, and Providers

## 1. Why Does the Same Prompt Produce Different Traces?

Spring AI allows sending a prompt in two primary ways: a **synchronous call** returning a complete response, or a **stream** returning a stream of response chunks. Both can use the same model and prompt, yet their observation lifecycles, metadata arrival timing, and trace structures are not necessarily identical.

The provider also shapes instrumentation. One integration may record both model operations and HTTP requests; another may emit model observations without exposing the same HTTP span. Streaming paths can also hand off execution to another thread, losing the parent-child link even though the spans are still recorded.

This lesson belongs to the **Model Observability** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module. The module combines datasets, relevance, fact checking, and RAG/tool-calling testing with metrics, traces, cost, and latency to isolate root causes of changes across prompt, model, and pipeline versions.

After this lesson, you will be able to:

- Distinguish observations at the `ChatClient`, `ChatModel`, and HTTP transport layers.
- Understand what is measured when calling `call()` versus subscribing to `stream()`.
- Read streaming flags and metadata on model spans and client spans.
- Compare OpenAI, Anthropic, and other providers in Spring AI 2.1.0.
- Explain why OpenAI streaming has HTTP spans without a parent link.
- Identify differences in usage, finish reasons, and retries.
- Analyze tool loops without miscounting model calls, HTTP attempts, and chunks.
- Design instrumentation tests across providers and invocation modes.

## 2. Three Observation Layers

A request typically passes through three layers:

| Layer | Observation/Span | Scope |
| --- | --- | --- |
| Framework | `spring.ai.chat.client` | One `ChatClient` invocation, including advisors and child operations |
| Model/provider | `gen_ai.client.operation` | One `ChatModel.call` or `ChatModel.stream` invocation |
| HTTP transport | E.g. `okhttp.requests` | One HTTP attempt to the provider, if instrumented by the adapter |

~~~mermaid
flowchart TD
    API["HTTP server / API request"] --> CC["spring.ai.chat.client"]
    CC --> ADV["spring.ai.advisor"]
    ADV --> MODEL["gen_ai.client.operation"]
    MODEL --> HTTP["HTTP observation if supported"]
    HTTP --> PROVIDER["Provider SDK / API"]
    PROVIDER --> RESP["ChatResponse or stream chunks"]
    MODEL --> USAGE["Model metadata / token usage"]
    CC --> RESULT["Result returned to application"]
~~~

`ChatClient` measures the framework-layer experience. `ChatModel` measures the specific model operation. HTTP observations measure network communication. One provider may support model observations without having the same HTTP span name or tracing structure as another provider.

**Do not sum durations of nested spans.** Child span time is already contained inside the parent span's time window. Pick the layer matching your question: endpoint latency, workflow latency, model latency, or HTTP attempt latency.

## 3. Synchronous Calls: `call()`

With `ChatModel.call(Prompt)`, the method returns a `ChatResponse` once the call completes. In model adapters supporting observability, Spring AI wraps that operation in a `gen_ai.client.operation` observation.

Synchronous trace example:

~~~text
POST /api/answer                         1.90 s
  spring.ai.chat.client                   1.72 s
    gen_ai.client.operation               1.48 s
      okhttp.requests                     1.39 s
~~~

These numbers are illustrative only. The model observation may record:

- `gen_ai.system`: provider identified by instrumentation.
- `gen_ai.request.model`: requested model.
- `gen_ai.response.model`: response-reported model, if available.
- `gen_ai.operation.name`: operation type, typically `chat`.
- Request options such as temperature, top-p, and token limits.
- Response ID, finish reason, and usage if supplied by the provider.
- Error state if the call throws an exception.

The `ChatResponse` returned from a synchronous call lets the application read metadata immediately inline. However, **HTTP success does not equal a correct answer**; relevance and fact checking remain separate evaluations.

### 3.1. Java Example

~~~java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

public final class SyncChatService {

    private final ChatModel chatModel;

    public SyncChatService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public ChatResponse answer(String question) {
        return chatModel.call(new Prompt(question));
    }
}
~~~

One `call()` corresponds to one model operation in an instrumented adapter. If the application retries by calling the method again, each invocation can produce a separate model observation. If retries happen inside the SDK, one model observation may wrap multiple HTTP attempts.

## 4. Streaming Calls: `stream()`

`ChatModel.stream(Prompt)` returns a `Flux<ChatResponse>`. The application receives chunks as the provider sends them instead of waiting for a complete response.

In reactive adapters, stream observations typically follow the **subscription lifecycle**: starting when the stream is subscribed and ending when it completes, errors, or is canceled. Lifecycle details can vary across adapters and versions; verify against the documentation for the provider you use.

~~~text
Subscribe
   |
   v
gen_ai.client.operation (stream=true)
   |
   +--> HTTP request / streaming response
   +--> chunk 1
   +--> chunk 2
   +--> chunk 3
   +--> final chunk / metadata (if any)
   |
   +--> onComplete / onError / cancel
   |
   v
Observation.stop()
~~~

A single stream invocation is normally **one model operation**, not one model span per token or chunk. Chunks are parts of the same response stream. If the provider retries or issues multiple HTTP requests, the number of HTTP attempts may exceed one.

### 4.1. Java Example with Flux

~~~java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import reactor.core.publisher.Flux;

public final class StreamingChatService {

    private final ChatModel chatModel;

    public StreamingChatService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public Flux<ChatResponse> stream(String question) {
        return chatModel.stream(new Prompt(question));
    }
}
~~~

With lazy reactive publishers, the request may start only upon subscription. If nobody subscribes or the subscriber cancels early, you cannot assume it completed normally.

### 4.2. Stream Duration Is Not TTFT

A stream may deliver its first chunk after 150 ms yet finish after 2.5 seconds. The model operation duration reflects the stream operation time per the adapter's lifecycle; it **is not automatically time to first token (TTFT)**.

If you need TTFT, separately record the subscription start timestamp and the timestamp of the first chunk containing text rendered by the UI. Also record when the stream completes, errors, or is canceled. Never treat HTTP headers arrival as TTFT if the first text token arrives later in the response body.

## 5. Streaming Flags Differ Between ChatClient and ChatModel

Spring AI exposes two useful observation attributes:

| Observation | Attribute | Cardinality | Meaning |
| --- | --- | --- | --- |
| `spring.ai.chat.client` | `spring.ai.chat.client.stream` | Low cardinality | Whether `ChatClient` is using call or stream |
| `gen_ai.client.operation` | `gen_ai.request.stream` | High cardinality | Model request in stream mode; appears only when `true` |

This creates an important distinction when analyzing metrics and traces:

- `spring.ai.chat.client.stream` is a low-cardinality key suitable as a metric grouping dimension.
- `gen_ai.request.stream` is a high-cardinality key recorded in traces; do not assume it exists as a Prometheus timer label.
- Calling `ChatModel` directly does not create an outer `spring.ai.chat.client` observation; the model observation can still exist if supported by the adapter.
- Using `ChatClient` can produce both the framework observation and model observations.

**Do not equate ChatClient stream counts with model stream counts** if a single `ChatClient` invocation calls the model multiple times due to tool loops, application-layer retries, or evaluators.

## 6. Comparison Table: call vs. stream

| Criterion | `call()` | `stream()` |
| --- | --- | --- |
| Return type | `ChatResponse` | `Flux<ChatResponse>` |
| How data arrives | One complete response | Multiple chunks over time |
| Execution timing | Synchronous on invocation | Reactive; executes on subscribe in lazy adapters |
| Model observation | One operation per model call | One operation per instrumented stream invocation |
| HTTP request | One request or multiple attempts on retry | One stream request or multiple attempts depending on retry/SDK |
| Usage metadata | Typically present in final response if provider reports it | May appear only on the final chunk or be missing |
| Finish reason | Usually read from generation metadata | May only be present when the stream finishes |
| Measuring TTFT | Not applicable like stream TTFT | Requires measuring first-chunk timing separately |
| Mid-way cancellation | No subscriber cancellation in the same sense | Can be canceled; usage may be incomplete |
| Tool calling | Model returns tool request; caller/ChatClient handles it | Tool-call parts may arrive across chunks; loop depends on orchestration |

This table describes typical API behavior; exact usage, retry, and tracing details depend on the provider adapter, SDK, and version.

## 7. Provider Support: "Has Observability" Does Not Mean "Same Spans"

Spring AI 2.1.0's Chat Models comparison table marks observability support for integrations including Anthropic, DeepSeek, Google GenAI, Groq, Mistral AI, MiniMax, NVIDIA, Ollama, OpenAI, OpenAI Responses API, Perplexity, Qxotic jinfer, and Amazon Bedrock Converse.

However, **Observability: Yes** does not guarantee every provider shares the same HTTP instrumentation, span names, parent-child wiring, or metadata. Always distinguish model-level observations from HTTP-layer observations.

| Integration/Provider | Model Observation | HTTP-Layer Detail Documented by Spring AI | Key Differences to Note |
| --- | --- | --- | --- |
| OpenAI Chat | Yes | `okhttp.requests` | Sync nested; streaming HTTP span not parented under model span |
| Anthropic | Yes | `okhttp.requests` | Default sync and stream nested; custom async client is an exception |
| Google GenAI | Yes in 2.1.0 comparison table | Do not assume OpenAI's HTTP span | Verify adapter metadata and stream lifecycle |
| Mistral AI | Yes in 2.1.0 comparison table | Do not assume `okhttp.requests` | Inspect model observation and provider transport separately |
| Ollama | Yes in 2.1.0 comparison table | Do not assume `okhttp.requests` | May run locally; endpoint/transport depends on config |
| DeepSeek | Yes in 2.1.0 comparison table | Do not assume `okhttp.requests` | OpenAI-compatible integration; backend semantics still distinct |
| Amazon Bedrock Converse | Yes in 2.1.0 comparison table | Do not assume `okhttp.requests` | Uses Bedrock SDK/API; inspect spans from AWS instrumentation |
| OpenAI-compatible proxy | Yes when using corresponding OpenAI module | May inherit OpenAI module transport | Proxy is not guaranteed to emit server-side spans or honor `traceparent` |

This table separates **general observability support** from **specifically documented HTTP-layer details**. When upgrading Spring AI, re-check the Chat Models Comparison and each provider's observability page, as integration lists can evolve.

## 8. OpenAI: Clear HTTP-Layer Differences Between call and stream

Spring AI 2.1.0 uses the OpenAI Java SDK and emits two Micrometer observation layers for OpenAI:

1. `gen_ai.client.operation` wrapping `OpenAiChatModel.call(...)` or `stream(...)`.
2. `okhttp.requests` wrapping each HTTP attempt, including method, URI, status code, and exception tags.

### 8.1. OpenAI Synchronous Call

For `call()`, the HTTP span is nested under the model span:

~~~text
gen_ai.client.operation (OpenAI call)
  └── okhttp.requests
        ├── HTTP method
        ├── URI / host
        ├── status code
        └── exception tags
~~~

`traceparent` is also propagated on outbound requests to gateways, proxies, or inference servers supporting W3C Trace Context.

### 8.2. OpenAI Streaming

For `stream()`, the HTTP span is still recorded and timers are still updated, yet the HTTP span **is not directly parented** under `gen_ai.client.operation`. The async streaming SDK offloads work to `ForkJoinPool.commonPool()` before invoking the HTTP client; the calling thread's observation context is lost across that boundary.

Key takeaways:

- Absence of a parent-child link **does not mean the HTTP observation was not created**.
- `traceparent` is still sent on the outbound request.
- You can locate `okhttp.requests` by host `api.openai.com` and correlate with the model span via trace ID or time window.
- Do not filter solely for child spans of the model span when investigating streaming.

### 8.3. OpenAI Streaming Usage Is Optional

For the OpenAI Chat Completions API, `spring.ai.openai.chat.stream-usage` defaults to `false`. When enabled:

~~~properties
spring.ai.openai.chat.stream-usage=true
~~~

The SDK requests an additional trailing chunk containing usage for the whole request. That chunk has empty `choices`; earlier chunks have `null` usage fields.

Consequences:

- If disabled, streams may omit the trailing token usage you expect.
- If enabled, consumers must handle the trailing chunk with no choices to read usage.
- Do not sum usage across chunks if individual chunks do not carry independent incremental usage.
- This is documented OpenAI Chat Completions behavior; do not extrapolate it blindly to every API or provider.

The OpenAI Responses API has its own contract; consult its documentation before applying Chat Completions properties.

## 9. Anthropic: Default Streaming Preserves Model/HTTP Linkage

Spring AI 2.1.0 uses the Anthropic Java SDK and emits:

- `gen_ai.client.operation` for each `AnthropicChatModel.call(...)` or `stream(...)`.
- `okhttp.requests` for each HTTP attempt to the Anthropic API.

For both call and stream, the HTTP observation is nested under the model observation by default. This differs from OpenAI streaming.

### 9.1. Exception When Passing a Custom Async Client

If the application constructs its own async client and passes it via:

~~~java
AnthropicChatModel chatModel = AnthropicChatModel.builder()
        .options(anthropicOptions)
        .anthropicClientAsync(customAsyncClient)
        .observationRegistry(observationRegistry)
        .build();
~~~

Spring AI still uses that client, yet HTTP observations from the custom client are not nested under the model observation by the default mechanism. Inspect client transport, interceptors, and context propagation separately.

### 9.2. Avoiding Duplicate SDK Spans

The Anthropic SDK can emit OpenTelemetry spans. Spring AI disables SDK spans in clients built by Spring AI itself because model and HTTP observations already cover those requests.

If you build a client yourself and pass it into the builder, its SDK tracing configuration stays active. Verify whether SDK spans and Spring AI observations emit duplicate records for the same request.

Anthropic can also emit server-side spans such as `anthropic.messages.create`. Joining them into your application trace requires `traceparent`, Claude Console telemetry configuration, and sharing the same observability backend. This is provider-side telemetry, not a span created by Spring AI.

## 10. Other Providers: Reading Support Levels Accurately

For Google GenAI, Mistral, Ollama, Bedrock Converse, and other adapters, start by verifying whether `gen_ai.client.operation` is emitted. Then check separately:

- Do `call()` and `stream()` follow the same observation convention?
- Does the stream observation start on subscribe and stop on terminal signal?
- Does the provider return response ID, finish reason, and token usage?
- Is there separate HTTP client instrumentation?
- Does the SDK have internal retries or a Spring AI retry template?
- Can the client be swapped for a custom transport?
- Does context propagation survive executor/thread/reactive boundaries?

Do not treat `okhttp.requests` as a mandatory check across every adapter. That name is an implementation detail of the OpenAI/Anthropic transport documented by Spring AI; other providers may use different SDKs, HTTP clients, and span names.

### 10.1. OpenAI-Compatible Endpoints

DeepSeek, Groq, NVIDIA, or Perplexity can be accessed via the OpenAI module configured with a compatible endpoint. When using `OpenAiChatModel`, the OpenAI module's model/HTTP instrumentation is your starting point for checks.

However, API compatibility only covers the wire contract. The backend might not support the exact same headers, usage fields, finish reasons, or server-side tracing as OpenAI itself. Inspect actual response metadata and traces rather than assuming behavior from the provider name.

## 11. Tool Calling Changes the Number of Model Operations

Starting in Spring AI 2.0, `ChatModel.call(prompt)` and `ChatModel.stream(prompt)` return the model's response, including any tool-call request; the low-level `ChatModel` itself does not run an internal tool loop.

With `ChatClient`, `ToolCallingAdvisor` can orchestrate the loop:

~~~mermaid
sequenceDiagram
    participant U as User
    participant CC as ChatClient
    participant M as ChatModel
    participant T as Tool
    U->>CC: Question
    CC->>M: Model call #1
    M-->>CC: Tool call request
    CC->>T: Execute tool
    T-->>CC: Tool result
    CC->>M: Model call #2
    M-->>CC: Final response
    CC-->>U: Answer
~~~

In a trace, a single `ChatClient` operation may contain:

- Multiple `gen_ai.client.operation` spans.
- One or more `spring.ai.tool` spans.
- Advisor spans, retrieval spans, and other steps.

Streaming can also interact with tool calling; providers may stream tool-call arguments in pieces. Never equate one user request with one model call.

### 11.1. Counting Properly When Comparing call and stream

| Quantity | Where to Count |
| --- | --- |
| User-facing workflows | `spring.ai.chat.client` |
| Model invocations | `gen_ai.client.operation` |
| HTTP attempts | Provider/SDK HTTP observations |
| Tool executions | `spring.ai.tool` |
| Stream chunks | Separate publisher/application instrumentation |

Never count chunks as model calls. Never count HTTP attempts as user requests. If a tool loop calls the model twice, that is two model operations within one workflow.

## 12. Metrics: Distinguishing ChatClient from ChatModel

Spring AI uses Micrometer Observation. For Prometheus, key series include:

| Metric | Meaning |
| --- | --- |
| `spring_ai_chat_client_seconds_count` | Completed ChatClient operations |
| `spring_ai_chat_client_seconds_sum` | Total duration of ChatClient operations |
| `spring_ai_chat_client_active_seconds_count` | Currently active ChatClient operations |
| `gen_ai_client_operation_seconds_count` | Completed model operations |
| `gen_ai_client_operation_seconds_sum` | Total duration of model operations |
| `gen_ai_client_operation_active_seconds_count` | Currently active model operations |
| `gen_ai_client_token_usage_total` | Token usage counter when reported by provider |

Exact series names depend on your registry; confirm at `/actuator/prometheus`. The `ChatClient` metric includes `spring_ai_chat_client_stream` to distinguish call vs. stream at the framework layer. Meanwhile, the model's `gen_ai.request.stream` is a high-cardinality trace attribute and should not be assumed present in timer labels.

### 12.1. Model Call Rate by Provider

~~~promql
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="chat"
  }[5m])
)
~~~

This query counts completed model operations—not chunks and not HTTP attempts.

### 12.2. Average Latency of Model Calls

~~~promql
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_sum{
    gen_ai_operation_name="chat"
  }[5m])
)
/
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="chat"
  }[5m])
)
~~~

This yields mean duration. For P95/P99, enable histogram buckets; Spring Boot does not export buckets for all timers by default.

### 12.3. Stream vs. Call at the ChatClient Layer

~~~promql
sum by (spring_ai_chat_client_stream) (
  rate(spring_ai_chat_client_seconds_count[5m])
)
~~~

The stream tag value is a boolean normalized into a label. This query shows completed ChatClient calls vs. streams by mode. It does not prove every provider has the same latency or the same number of inner model operations per workflow.

### 12.4. Token Usage Can Be Missing in Streams

`gen_ai_client_token_usage_total` only increments when the provider reports token usage. If a stream does not emit trailing usage, the timer can still record the model operation while the token counter stays flat.

Therefore:

- Never interpret a flat token counter as the model consuming zero tokens.
- Compare usage coverage across providers and call/stream modes.
- Use response metadata or provider billing when audits are needed.
- Never sum `input`, `output`, and `total` together.

## 13. Enabling Observability

In Spring Boot, Spring AI 2.1.0 docs highlight the foundational dependencies:

- `spring-boot-starter-actuator`.
- A tracing bridge such as `micrometer-tracing-bridge-otel` or `micrometer-tracing-bridge-brave`.
- Exporters/collectors matching your trace backend and metrics registry.

Example sampling configuration for testing:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  tracing:
    sampling:
      probability: 1.0
~~~

`probability: 1.0` is suited for demos or controlled tests; production must balance traffic volume, storage cost, and sampling policy. Actuator configuration does not spin up a trace backend on its own.

For non-Spring Boot applications, pass `ObservationRegistry` into the provider model's builder where supported. The registry must have appropriate handlers/tracing bridges; passing an empty registry does not guarantee spans are exported.

## 14. Testing Differences Across call, stream, and Providers

Do not verify merely that "a span exists." A useful integration test suite checks both structure and metadata.

| Test Case | What to Verify |
| --- | --- |
| OpenAI `call()` | Both model and HTTP observations exist; HTTP span is nested |
| OpenAI `stream()` | Model observation exists; HTTP observation recorded; parent link may be absent |
| Anthropic `call()` | Both model and HTTP observations exist; HTTP span is nested |
| Default Anthropic `stream()` | HTTP span is nested under model span |
| Anthropic custom async client | Verify transport instrumentation and parent link separately |
| Other provider `call()` | Model observation, provider tag, response metadata |
| Other provider `stream()` | Observation lifecycle, cancellation, usage metadata |
| Canceled stream | Observation stops; status is not misrecorded as success |
| Stream with tool call | Distinguish model operations, tool execution, and chunks |
| Provider omitting token usage | Timer still records; token counter does not increment |
| Internal SDK retries | One model operation may relate to multiple HTTP attempts |

### 14.1. Integration Testing with ObservationRegistry

You can use `TestObservationRegistry` in tests to capture observations without sending traces to an external backend. Conceptual test structure:

~~~java
// Pseudocode: helper names and assertions depend on your test setup version.
TestObservationRegistry registry = TestObservationRegistry.create();

// Create a ChatModel test double or provider model
// already configured to use this registry.
ChatResponse response = chatModel.call(prompt);

// Verify observation named gen_ai.client.operation
// and low-cardinality keys such as gen_ai.system/model.
~~~

For streams, subscribe and await a terminal signal before asserting that the observation stopped. Simply creating a `Flux` and asserting immediately can yield false results because the publisher has not executed yet.

Do not use test doubles to prove real SDK HTTP spans are generated. To verify HTTP transport, run an integration test with a mock web server or provider-compatible test environment and assert HTTP observations directly.

### 14.2. Testing the Stream Lifecycle

A stream test should cover three termination paths:

- `onComplete`: stream finishes normally.
- `onError`: provider/transport emits an error.
- `cancel`: subscriber cancels before completion.

All three must stop the observation so active timers do not grow indefinitely. However, business statuses must stay distinct: completed, failed, and canceled. Never turn a cancellation into a success merely because the publisher stopped.

## 15. Diagnosing Divergent Numbers Between call and stream

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| `call` has usage, `stream` does not | Provider did not send trailing usage chunk or option disabled | Inspect stream usage contract |
| Model span exists, HTTP span does not | Adapter does not instrument HTTP layer or custom client | Check provider docs/transport |
| OpenAI stream has detached HTTP span | Async SDK lost observation context | Search `okhttp.requests` globally in backend |
| Anthropic stream has child span | Documented default behavior | Verify no custom async client is used |
| Model timer increments yet token counter stays flat | Provider does not report usage | Inspect response metadata/billing |
| ChatClient count lower than model operation count | One workflow executes multiple model calls | Check tool loops and evaluators |
| Model operation count lower than HTTP attempts | SDK retried inside one model call | Check retry policy and HTTP spans |
| Stream latency very high despite fast first chunk | Measuring full-stream duration | Measure TTFT separately |
| Active operations never decrease | Unfinished stream, hung subscriber, or lifecycle leak | Inspect cancel/error paths and adapter |
| Provider proxy has no server-side spans | Backend ignores `traceparent` or does not export traces | Check W3C propagation and telemetry backend |

### 15.1. Investigation Workflow

1. Determine whether `ChatClient` or direct `ChatModel` was used.
2. Identify call vs. stream mode and provider adapter/version.
3. Locate `spring.ai.chat.client` and `gen_ai.client.operation`.
4. Check whether the model span carries `gen_ai.request.stream` in the trace.
5. Check HTTP observations per provider docs rather than searching child spans only.
6. Inspect statuses, exceptions, retries, and response metadata.
7. Check whether usage/finish reason was supplied by the provider.
8. For streams, check the terminal signal and TTFT.
9. If tool calling occurred, separate each model operation from tool spans.
10. Classify missing span, missing parent link, missing export, and missing metadata as distinct findings.

## 16. Protecting Data and Avoiding Cardinality Explosion

Spring AI does not emit prompt/completion content by default because they may contain sensitive data. Related flags:

~~~properties
spring.ai.chat.client.observations.log-prompt=false
spring.ai.chat.client.observations.log-completion=false
spring.ai.chat.observations.log-prompt=false
spring.ai.chat.observations.log-completion=false
spring.ai.chat.observations.include-error-logging=false
~~~

Never enable logging of prompts, completions, or tool arguments merely to tell call from stream. Usually model, provider, stream flag, latency, status, and usage suffice.

Never use high-cardinality values as metric labels:

- User ID, email, phone number, order ID.
- Request UUID or unique case ID.
- Raw prompt, response, RAG context, or tool arguments.
- API keys, bearer tokens, or URIs containing secrets.

`spring.ai.tools.observations.include-content` defaults to `false`. If enabled for tool debugging, enforce redaction, access control, and retention policies.

## 17. Hands-On Exercises

### Exercise 1. Same Prompt, Two Modes

Send the same prompt via `ChatModel.call()` and `ChatModel.stream()`. Compare model observation counts, duration, usage, finish reasons, and HTTP spans. Explain why streams have multiple chunks without necessarily creating multiple model operations.

### Exercise 2. Comparing OpenAI

Run an OpenAI call and stream. Confirm the call's HTTP span nests under the model span; locate the stream's HTTP span across the backend. Try `spring.ai.openai.chat.stream-usage=true` and inspect the trailing usage chunk.

### Exercise 3. Comparing Anthropic

Run Anthropic sync and streaming with the default client. Confirm the parent-child relationship. In a separate test, pass a custom async client and observe the difference.

### Exercise 4. Provider Matrix

Run at least two different providers, such as Ollama and Google GenAI or Bedrock. Record actual model observations, response metadata, and transport spans. Do not assume both emit `okhttp.requests`.

### Exercise 5. Tool Calling

Execute a `ChatClient` request requiring two model turns and one tool. Count ChatClient operations, model operations, and tool observations. Compare with calling `ChatModel` directly to see the low-level API return the tool request to the caller.

### Exercise 6. Streaming Cancellation

Subscribe to a stream, receive a few chunks, and then cancel. Verify the observation stops, the active timer drops, and usage is recorded as missing/partial when no trailing metadata arrives.

### Exercise 7. Dashboard

Build a dashboard showing:
- ChatClient call/stream counts.
- Model operation rate by provider.
- Mean/P95 model duration.
- Active model operations.
- Token usage and usage coverage.
- HTTP attempts/statuses if supported by the provider.

Use accurate titles and layer-matched denominators; never label model operation count as user request count.

## 18. Summary

Spring AI instrumentation spans multiple layers and differs across call, stream, and providers:

- `spring.ai.chat.client` observes framework-layer operations and carries `spring.ai.chat.client.stream`.
- `gen_ai.client.operation` observes each model invocation; `gen_ai.request.stream` is a trace attribute for stream requests.
- `stream()` returns a `Flux` of chunks; chunks do not automatically correspond to multiple model spans. Stream duration is not TTFT.
- OpenAI and Anthropic add the `okhttp.requests` HTTP observation. OpenAI streaming records the HTTP span without a parent link due to the async SDK; Anthropic streaming nests by default unless a custom async client is supplied.
- Other providers show observability support in the 2.1.0 comparison table, yet you cannot assume identical HTTP spans, metadata, or stream semantics.
- Tool loops, retries, and evaluators can create multiple model operations inside one user workflow.
- Usage, finish reasons, and trace metadata vary by provider; streams may lack usage without a trailing usage event.

Design test suites across the matrix **provider × call/stream × success/error/cancel × tool/retry**, then correlate traces with datasets, relevance, fact checking, RAG context, and prompt/model versions. Doing so lets your team distinguish instrumentation gaps, SDK/transport differences, and genuine quality regressions.

## References

- [Spring AI 2.1.0 Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient, Advisor, ChatModel observations, stream attributes, token metrics, and privacy defaults.
- [Spring AI 2.1.0 — Chat Models Comparison](https://docs.spring.io/spring-ai/reference/api/chat/comparison.html): provider capabilities and Observability column.
- [Spring AI 2.1.0 — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): OpenAI model/HTTP observations, streaming parent limitation, stream usage, connection pool, and custom HTTP client.
- [Spring AI 2.1.0 — Anthropic Chat](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html): Anthropic sync/streaming observations, custom async client, SDK spans, and server-side tracing.
- [Spring AI 2.1.0 — Metrics and Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): timers, active timers, token counters, and metric keys.
- [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): ChatModel tool execution loop changes in Spring AI 2.0.
- [Spring Boot Reference — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing bridges, sampling, and context propagation.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` header and distributed tracing propagation.
