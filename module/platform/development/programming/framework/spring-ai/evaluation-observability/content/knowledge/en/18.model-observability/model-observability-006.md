# Model Observability: Interaction Between the Model Span and Underlying HTTP Spans

## 1. Why Observe Both Layers?

When a Spring AI application calls a model provider, a request may traverse multiple layers: the application's HTTP endpoint, `ChatClient`, advisors/RAG, `ChatModel`, the SDK, and the provider's HTTP client. A single overall span tells you how long the operation took, yet it is insufficient to pinpoint whether time was spent in the model layer, SDK, network, gateway, or other pipeline steps.

Spring AI 2.1.0 provides two key observation layers for OpenAI and Anthropic integrations:

- **Model span:** `gen_ai.client.operation`, wrapping `ChatModel.call(...)` or `ChatModel.stream(...)`, carrying request parameters, response metadata, and token usage.
- **HTTP span:** `okhttp.requests`, wrapping each HTTP attempt to the provider API, recording HTTP method, URI, status code, and exception tags.

For synchronous calls, the HTTP span is nested underneath the model span. Anthropic streaming also preserves this relationship when using the default client created by Spring AI. OpenAI streaming has a notable caveat: the HTTP span is still recorded, yet it is not parented directly under the model span because the SDK's async path loses the observation context when switching threads.

This lesson belongs to the **Model Observability** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module. The module combines datasets, relevance, fact checking, and RAG/tool-calling testing with metrics, traces, cost, and latency. Understanding the relationship between model and HTTP spans helps identify which layer caused slowness or failure before concluding that a model or prompt degraded in quality.

**After this lesson, you will be able to:**

1. Distinguish `gen_ai.client.operation` from `okhttp.requests`.
2. Read parent-child relationships and the meaning of duration at each layer.
3. Explain the differences among OpenAI sync, OpenAI streaming, Anthropic sync/streaming, and custom async clients.
4. Understand how `traceparent` is propagated to gateways and proxies.
5. Analyze retries, HTTP statuses, exceptions, and model metadata within the same request.
6. Enable tracing with Spring Boot or pass `ObservationRegistry` during manual configuration.
7. Investigate cases where the HTTP span does not appear under the model span without wrongly concluding instrumentation is broken.
8. Correlate operational traces with RAG quality, tool calling, and evaluation suites.

## 2. Where Do the Two Observation Layers Sit in the Processing Flow?

A typical flow:

~~~mermaid
flowchart TD
    API["Application HTTP request"] --> CLIENT["spring.ai.chat.client"]
    CLIENT --> ADV["Advisor / RAG / memory"]
    ADV --> MODEL["gen_ai.client.operation"]
    MODEL --> HTTP["okhttp.requests"]
    HTTP --> SDK["Provider API / gateway"]
    SDK --> RESP["Provider response"]
    MODEL --> METRICS["Model metrics and token usage"]
    HTTP --> HTTPMETRICS["HTTP metrics / status / exception"]
    CLIENT --> RESULT["Result returned to application"]
~~~

This diagram shows a conceptual structure. In a real trace, spans appear only when the corresponding layer is instrumented; vector stores, tools, and HTTP servers may create separate branches. Not all `ChatModel` implementations use OkHttp or emit `okhttp.requests`.

| Layer | Observation/Span | Scope Measured |
| --- | --- | --- |
| Application HTTP server | Server request observation | End-to-end endpoint duration |
| `ChatClient` | `spring.ai.chat.client` | Client/framework operation duration |
| Advisor | `spring.ai.advisor` | Advisor duration and nested steps |
| `ChatModel` | `gen_ai.client.operation` | Model operation at the Spring AI layer |
| OpenAI/Anthropic HTTP client | `okhttp.requests` | Each HTTP attempt to the provider or compatible endpoint |
| Tool | `spring.ai.tool` | Tool callback execution duration |

The model span and HTTP span are not two names for the same measurement. The model span reflects **one model call at the Spring AI layer**; the HTTP span reflects **one network communication attempt**.

## 3. What Does the Model Span `gen_ai.client.operation` Record?

Spring AI creates this observation when calling `ChatModel.call(...)` or `ChatModel.stream(...)` on supported implementations. The span may contain:

- Provider: `gen_ai.system`.
- Requested model: `gen_ai.request.model`.
- Response-reported model: `gen_ai.response.model`, if available.
- Operation name: `gen_ai.operation.name`.
- Request parameters such as temperature, top-p, or token limits.
- Response ID and finish reason when provided.
- Input, output, total, and cache token usage when available.
- Model operation exception/error if the call failed.

The model span answers: **"How did the model call at the Spring AI layer proceed?"**

It is useful for comparing latency and token usage across models/providers. However, the model span does not necessarily show how long each individual HTTP attempt took or which status code it received. That is why observing the HTTP layer is also necessary.

## 4. What Does the HTTP Span `okhttp.requests` Record?

In the OpenAI and Anthropic integrations described by Spring AI 2.1.0, the HTTP span wraps **each HTTP attempt** made by the SDK. It can provide:

| Attribute | Diagnostic Meaning |
| --- | --- |
| HTTP method | Whether the request used POST, GET, or another method |
| URI/host | Provider endpoint, gateway, or proxy |
| HTTP status code | HTTP outcome of the attempt |
| Exception tags | Transport/client error raised during the attempt |
| Trace context | Outbound `traceparent` header propagated on the request |

The HTTP span answers: **"How did this specific network exchange proceed?"**

For instance, suppose a model operation takes 2.4 seconds, of which the HTTP attempt takes 2.1 seconds. The remainder may include pre/post-HTTP processing, request/response mapping, SDK overhead, backoff, or other work. This is only a conceptual way to read the numbers; do not label the difference "Spring AI overhead" without instrumenting those components.

### 4.1. Do Not Substitute One Layer for the Other

With only HTTP spans, you can see the endpoint, status, and exceptions, yet struggle to tell which model was used, whether the role was answer or judge, or how generation stopped.

With only model spans, you know the provider/model and overall model operation duration, yet struggle to inspect individual HTTP attempts.

Do not infer HTTP status from finish reasons; likewise, do not infer answer quality from HTTP 200.

## 5. Parent-Child Relationship in Synchronous Calls

For synchronous OpenAI or Anthropic calls, a trace typically looks like:

~~~text
POST /api/ask                         2.80 s
  spring.ai.chat.client               2.55 s
    gen_ai.client.operation           2.20 s
      okhttp.requests                 2.08 s
~~~

These durations are hypothetical figures. In this structure:

- `gen_ai.client.operation` is the parent of `okhttp.requests`.
- The HTTP span starts and finishes within the model operation's lifespan.
- Trace UIs can expand the model span to inspect the underlying HTTP attempt.
- `traceparent` is propagated over HTTP so downstream systems can continue the trace.

**Do not sum parent and child durations.** If the model span is 2.20 seconds and the HTTP child is 2.08 seconds, the total is not 4.28 seconds. The child's duration is already contained inside the parent's duration.

Choose the right span for your question:

- End-to-end latency: server/API span.
- Client workflow latency: `spring.ai.chat.client`.
- Model operation latency: `gen_ai.client.operation`.
- HTTP attempt latency: `okhttp.requests`.

## 6. OpenAI and Anthropic: Similarities and Differences

Spring AI 2.1.0 uses each provider's official SDK and configures an instrumented OkHttp transport for HTTP.

| Provider / Mode | Model Span | HTTP Span | Default Relationship |
| --- | --- | --- | --- |
| OpenAI `call(...)` | Yes | Yes | HTTP span nested under model span |
| OpenAI `stream(...)` | Yes | Yes | HTTP span recorded, not parented under model span |
| Anthropic `call(...)` | Yes | Yes | HTTP span nested under model span |
| Anthropic `stream(...)` with default async client | Yes | Yes | HTTP span nested under model span |
| Anthropic streaming with custom async client | Yes | Depends on configured client | Do not assume HTTP span sits under model span |

A differing span tree does not necessarily mean a provider lacks telemetry. It may simply reflect a limitation of the async/SDK execution path.

## 7. OpenAI Streaming: HTTP Span Recorded Without Model Span as Parent

This is an important exception in Spring AI 2.1.0.

With OpenAI streaming, the Java SDK offloads async processing to `ForkJoinPool.commonPool()` before invoking Spring AI's HTTP client. Across that thread switch, the calling thread's observation context is lost. Consequently:

- `gen_ai.client.operation` is still recorded.
- `okhttp.requests` is still recorded in the registry.
- Timers/metrics are still recorded.
- The `traceparent` header is still propagated on outbound requests.
- However, `okhttp.requests` is **not directly parented** under the model span in the trace tree.

Illustrative diagram:

~~~text
POST /api/stream
  spring.ai.chat.client
    gen_ai.client.operation
      (model stream lifecycle)

okhttp.requests
  HTTP attempt to api.openai.com
  (recorded but not parented under the model span)
~~~

Where it actually displays depends on the trace backend. Spring AI's OpenAI documentation recommends searching for `okhttp.requests` spans by host `api.openai.com`, then correlating with the corresponding `gen_ai.client.operation` using **trace ID or time window**.

### 7.1. Workflow to Locate the HTTP Span for OpenAI Streaming

1. Find `gen_ai.client.operation` by provider, model, operation, and timestamp.
2. Note the trace ID, start/end timestamps, and requested model.
3. Search `okhttp.requests` across the entire trace backend for host `api.openai.com`.
4. Correlate by trace ID if the backend displays them in the same trace; otherwise use timestamps and request time windows.
5. Inspect status codes, exception tags, and HTTP attempt counts.
6. Cross-check token usage and finish reason on the model span or response metadata.
7. Explicitly note that the HTTP span was recorded even though the parent link was not preserved.

Do not run a query filtering solely for child spans of `gen_ai.client.operation` and conclude that OpenAI streaming emits no HTTP observations. That filter will miss the exact HTTP spans you need to inspect.

## 8. Anthropic Streaming and Custom Async Clients

With the default client built by Spring AI, Anthropic streaming keeps the HTTP span underneath `gen_ai.client.operation`. The documentation notes an exception: if you supply your own async client via `AnthropicChatModel.builder().anthropicClientAsync(...)`, Spring AI continues to use that client, yet HTTP observations are not nested under the model observation in the same default way.

When providing a custom client, verify:

- Does the client use an HTTP transport instrumented by Spring AI?
- Is an `ObservationRegistry` or corresponding interceptor wired?
- Is `traceparent` propagated on outbound requests?
- Is SDK tracing enabled in parallel with Spring AI instrumentation?
- Are two spans being created for the same HTTP attempt?

Spring AI disables the Anthropic SDK's built-in OpenTelemetry spans in clients **created by Spring AI itself**, because the model and HTTP observations already cover those requests. If you construct a client yourself and pass it into the builder, that client's SDK tracing configuration stays intact. If both mechanisms are active, inspect the trace tree to avoid duplicate spans or conflicting hierarchies that are hard to correlate.

## 9. `traceparent`: Connecting Traces from Application to Gateway/Provider

W3C Trace Context uses the `traceparent` header to propagate trace context across services. Spring AI's HTTP client instrumentation sends this header on requests to compatible providers, AI gateways, proxies, or inference servers.

~~~text
Spring Boot application
  |
  | traceparent: 00-<trace-id>-<parent-id>-<flags>
  v
OkHttp client (Spring AI)
  |
  | HTTP request + traceparent
  v
AI Gateway / Proxy / Inference server
  |
  v
Downstream service spans (if the system receives and exports traces)
~~~

Sending the header **does not guarantee** the provider will emit server-side spans or display them in the same backend. The destination system must support W3C propagation, emit spans, and export them to a trace backend that can join them.

### 9.1. Anthropic Server-Side Spans

The Claude API can emit server-side spans, such as `anthropic.messages.create`. According to Spring AI docs, because requests carry `traceparent`, these spans can appear beneath `okhttp.requests` in the same trace if both Anthropic's telemetry and your application export to the same observability platform.

Key prerequisites:

- The organization configures a telemetry destination in the Claude Console.
- The application and Anthropic export traces to the same platform.
- Documentation suggests filtering by `service.name=claude-platform`.
- The Claude API honors the sampled flag in `traceparent`; requests unsampled by the application will not emit server-side spans either.
- If using B3 propagation, also enable W3C propagation so Anthropic receives `traceparent`.
- Claude Platform on AWS does not yet read `traceparent` per the referenced current documentation; spans for those requests may start a separate trace.

This is provider-side telemetry, **not** the `okhttp.requests` HTTP span created by Spring AI. The two sides complement each other: one describes the request leaving the application, while the other describes processing at the provider.

## 10. Retries: One Model Operation Can Have Multiple HTTP Attempts

A single model call may make multiple HTTP attempts due to rate limits, transient errors, or SDK retry policies. An HTTP observation is created for **each HTTP attempt**; the model observation wraps the model operation at the Spring AI layer.

Hypothetical example:

~~~text
gen_ai.client.operation                3.4 s
  okhttp.requests                      0.4 s  HTTP 429
  (backoff)                            1.0 s
  okhttp.requests                      0.5 s  HTTP 503
  (backoff)                            0.5 s
  okhttp.requests                      0.8 s  HTTP 200
~~~

Actual structure depends on the SDK, retry policy, and provider adapter. The example illustrates that one model operation can involve multiple HTTP attempts, while backoff waiting time is not necessarily enclosed inside a single attempt's HTTP span.

When analyzing:

- Count `gen_ai.client.operation` for model operations at the Spring AI layer.
- Count `okhttp.requests` for instrumented HTTP attempts.
- Inspect status/exception tags on each HTTP span.
- Review retry policies in both Spring AI and the SDK to prevent two retry layers from multiplying attempts.
- Do not treat an HTTP 429/503 on the first attempt as the final outcome if a later retry succeeded.
- Do not sum model duration and HTTP duration to get total latency.

If retries happen inside the SDK, one model observation may contain multiple HTTP attempts. If the application re-invokes `ChatModel` at an outer layer, multiple model observations may appear. Determine **at which layer retries occur** before computing error rates.

## 11. Configuring Observability in Spring Boot

According to Spring AI 2.1.0 docs, in Spring Boot, when `spring-boot-starter-actuator` and a tracing bridge such as `micrometer-tracing-bridge-otel` or `micrometer-tracing-bridge-brave` are present, both observation layers for OpenAI/Anthropic are wired automatically.

Example application configuration:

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

`probability: 1.0` is suitable only for demos or controlled load tests to inspect every trace. Production needs a sampling policy tailored to traffic volume, storage cost, and diagnostic needs. This configuration does not automatically provision a Prometheus server or trace backend; configure exporters/collectors according to your platform.

Exact dependencies depend on your Spring Boot version and tracing bridge managed through a BOM. Do not mix artifact names across Spring Boot major versions.

### 11.1. Non-Spring Boot Applications

When constructing models manually outside auto-configuration, pass `ObservationRegistry` into the builder.

OpenAI:

~~~java
OpenAiChatModel chatModel = OpenAiChatModel.builder()
        .options(openAiOptions)
        .observationRegistry(observationRegistry)
        .build();
~~~

Anthropic:

~~~java
AnthropicChatModel chatModel = AnthropicChatModel.builder()
        .options(anthropicOptions)
        .observationRegistry(observationRegistry)
        .build();
~~~

`observationRegistry` must be configured with the appropriate observation handlers and tracing bridge. Passing a registry with no tracing handler does not guarantee trace spans reach a backend. Distinguish **observations being created** from **the trace exporter receiving data**.

### 11.2. Connection-Pool Metrics Are Complementary

Spring AI can bind OkHttp connection-pool gauges, for example:

~~~text
okhttp.pool.connection.count
  state=active | idle
  client.kind=sync | async
~~~

These gauges help investigate pool saturation, concurrency, and connection reuse. They do not replace per-request HTTP spans and are not required for parent-child tracing. OpenAI/Anthropic docs describe enabling connection-pool metrics through the corresponding model configuration; they are off by default.

## 12. Reading Traces to Identify Slow Layers

Suppose an illustrative synchronous trace looks like:

~~~text
POST /api/ask                                      2.90 s
  spring.ai.chat.client                            2.65 s
    spring.ai.advisor: retrieval                   0.38 s
      db.vector.client.operation                   0.30 s
    gen_ai.client.operation (openai)               2.10 s
      okhttp.requests (HTTP 200)                   1.95 s
    spring.ai.tool (lookupPolicy)                  0.12 s
~~~

These numbers are hypothetical. Read them in order:

1. **Endpoint:** total time the user waited.
2. **ChatClient:** time at the orchestration layer.
3. **Advisor/vector store:** time spent fetching context.
4. **Model span:** time of the model operation.
5. **HTTP child:** time of the attempt to the provider.
6. **Tool span:** time spent executing the tool.

If the model span is slow and the HTTP span accounts for most of it, investigate network/provider, gateway, server latency, and retries. If the model span is slow yet the HTTP span is short, inspect SDK processing, mapping, backoff, or uninstrumented steps. If `ChatClient` is slow while the model span is short, inspect advisors, retrieval, tools, and post-processing.

**Do not subtract HTTP duration from model duration and call it "Spring AI overhead"** when multiple HTTP attempts, asynchronous work, or incomplete spans may exist. It is merely the portion of time not explained by the HTTP span currently under view.

## 13. Reading Errors at Both Layers

| Scenario | HTTP Span | Model Span | Interpretation |
| --- | --- | --- | --- |
| HTTP 200 and model returns response | Status 200 | Usually finishes normally | API call succeeded; content still needs evaluation |
| HTTP 429 followed by successful retry | Multiple attempts, differing statuses | May finish successfully | Investigate quota/retries; do not treat the first attempt as final |
| Timeout/network error | May have exception tag, no status | May end with exception | Transport or deadline error |
| Provider returns HTTP 400 | Status 400 | May have exception | Invalid or rejected request/model options |
| HTTP 200 yet response mapping fails | HTTP request succeeded | Model layer may error processing response | Inspect SDK/adapter/deserialization |
| HTTP 200 and relevance fails | HTTP succeeded | Model call may succeed | Content/context/rubric quality issue |
| Model requests a tool call | HTTP model call succeeded | Has tool-call finish reason | Tool execution observed in another span |

A successful HTTP status does not prove the answer is accurate. A model exception also does not always tell you which HTTP attempt failed; inspect both span layers and protected logs.

## 14. Do Not Confuse HTTP Latency with User Latency

A single request can perform multiple model calls due to tool calling, evaluators, or retries:

~~~text
ChatClient request
  gen_ai.client.operation #1
    okhttp.requests #1
  spring.ai.tool
  gen_ai.client.operation #2
    okhttp.requests #2
  quality.evaluation
    gen_ai.client.operation #3
      okhttp.requests #3
~~~

One user request does not equal one HTTP request or one model call. When measuring latency:

- **End-to-end:** server/API span.
- **ChatClient workflow:** `spring.ai.chat.client`.
- **Per model call:** `gen_ai.client.operation`.
- **Per HTTP attempt:** `okhttp.requests`.
- **Tool execution:** `spring.ai.tool`.

Nested spans measure different time scopes. Never sum parent-child durations; never use HTTP attempts as the denominator for user request rate.

### 14.1. Streaming and Time to First Token

A stream may emit its first chunk early yet continue running for a long time. The HTTP span does not specifically measure **time to first token (TTFT)**; it measures the HTTP request/response over the client lifecycle. Nor does the model stream observation replace a separately instrumented first-chunk timestamp.

If the product needs TTFT:

1. Record the subscription start timestamp.
2. Record the timestamp of the first chunk containing displayable text.
3. Record the timestamp when the stream completes or is canceled.
4. Separate `onComplete`, `onError`, and `cancel`.
5. Do not treat the HTTP response headers timestamp as TTFT if the first text token arrives later.

## 15. Customizing the HTTP Client: Preserving Instrumentation When Changing Transport

Spring AI allows customizing provider HTTP client builders. OpenAI has `OpenAiHttpClientBuilderCustomizer`; Anthropic has `AnthropicHttpClientBuilderCustomizer`. These hooks let you add interceptors, configure proxies/SSL, connection pools, or dispatcher executors.

When customizing:

- Start from the builder provided by Spring AI to preserve defaults and observation interceptors.
- If replacing the transport/client entirely, re-verify HTTP observations and `traceparent` propagation.
- Never add an interceptor that logs raw prompts or authorization headers.
- For the Anthropic customizer, the documentation notes it is invoked twice per model — once for the sync client and once for the async client. Customizer code must be idempotent.
- If passing a custom Anthropic async client via `anthropicClientAsync(...)`, separately verify span relationships for streaming.
- If enabling SDK OpenTelemetry spans alongside Spring AI observations, check for duplicate spans before deploying.

Do not discard default instrumentation merely to change a timeout or proxy if the builder customizer already supports those settings.

## 16. Protecting Data in HTTP Spans and Traces

HTTP spans need host, method, status, and exceptions for diagnostics. However, URIs, headers, or exception messages can contain sensitive data depending on gateway configuration.

Principles:

- Never log API keys, bearer tokens, or authorization headers.
- Never record raw prompts, responses, RAG documents, or tool arguments just to link spans.
- Inspect URIs and custom headers before exporting telemetry.
- Use trace IDs to correlate redacted logs; never use user IDs as metric labels.
- Restrict trace backend access permissions and retention periods.
- Keep prompt/completion logging disabled unless there is an approved debugging need.

Spring AI does not emit prompt/completion content by default because they can be large and sensitive. Enable content logging only with a specific purpose, redaction, access controls, and retention policies.

## 17. Investigation Workflow When No HTTP Span Appears Under the Model Span

1. Identify the provider and Spring AI/SDK versions.
2. Check whether the model span `gen_ai.client.operation` was recorded.
3. Search `okhttp.requests` across the entire trace backend, not only child spans.
4. Check whether the request was synchronous or streaming.
5. For OpenAI streaming, search by host `api.openai.com` and correlate using trace ID/timestamp.
6. For Anthropic, check whether a custom async client was passed via the builder.
7. Check whether any custom HTTP client preserved Spring AI instrumentation.
8. Check the tracing bridge, `ObservationRegistry`, sampling, and exporter.
9. Check downstream `traceparent` propagation and whether the backend joins spans.
10. Conclude distinctly: span not created, span not exported, or span recorded without a parent link.

These three cases require different fixes. **Not seeing a child span in the UI does not prove the HTTP request never occurred.**

### 17.1. Symptom Matrix

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Model span exists, no HTTP span visible | Provider/transport uninstrumented or trace filtered | Search `okhttp.requests` globally, check custom clients |
| OpenAI sync has child, streaming does not | Async context propagation limitation | Correlate HTTP span by host, trace ID, or timestamp |
| Anthropic streaming custom async is detached | Application-provided async client | Inspect `anthropicClientAsync(...)` and instrumentation |
| HTTP span exists without model span | HTTP client called outside ChatModel or model span filtered | Check trace context and code path |
| Two identical HTTP spans for one request | Retries, duplicate instrumentation, or SDK spans | Compare timestamps, attributes, and tracing config |
| Model span much longer than HTTP span | Backoff, SDK/response processing, async work, or missing spans | Check retries and related spans |
| No server-side spans | Provider unsupported or telemetry unconfigured | Check provider console and W3C propagation |
| HTTP 200 yet evaluation fails | API succeeded but content fell short | Inspect answer, context, relevance, and fact-check verdict |
| Spans lack matching trace ID | Different context propagation, sampling, or backends | Check `traceparent`, W3C/B3, and collector |

## 18. Hands-On Exercises

### Exercise 1. Observing a Synchronous Call

Enable Actuator and a tracing bridge in Spring Boot. Call OpenAI `ChatModel.call(...)`, then locate `gen_ai.client.operation` and `okhttp.requests`. Record provider, model, HTTP status, and duration of each span. Confirm the HTTP span is a child of the model span.

### Exercise 2. Comparing OpenAI Streaming

Run the same prompt through `ChatModel.stream(...)`. Search HTTP spans across the entire backend, including spans not nested under the model span. Compare sync and streaming; explain the role of `ForkJoinPool.commonPool()` in losing observation context.

### Exercise 3. Anthropic Streaming

Run Anthropic streaming with Spring AI's default client. Confirm the HTTP span sits under the model span. If testing a custom async client in a separate environment, note the difference and do not assume the default parent relationship remains intact.

### Exercise 4. Inspecting traceparent

Call an AI gateway under your control. Confirm the request carries W3C `traceparent`, then configure the gateway to export server-side spans to the same trace backend. Compare traces before and after the gateway supports propagation.

### Exercise 5. Simulating Retries

Create a test endpoint that returns transient errors before succeeding. Observe the count of HTTP attempts and model operations. Determine whether retries live in the SDK, Spring AI, or application layer. Never assume HTTP span count always equals model span count.

### Exercise 6. Analyzing a RAG Request

Build a request involving retrieval, a model call, and a tool callback. Read the API, ChatClient, advisor, vector store, model, HTTP, and tool spans. Identify which layer took the most time without double-counting parent/child durations.

### Exercise 7. Investigating a Trace Missing a Child Span

Given a trace containing `gen_ai.client.operation` without `okhttp.requests` underneath, follow the diagnostic workflow in Section 17: inspect provider, streaming, custom client, sampling, registry, and trace backend. Write a conclusion distinguishing "no span" from "no parent link."

## 19. Summary

In Spring AI 2.1.0, `gen_ai.client.operation` and `okhttp.requests` observe two distinct layers:

- **The model span** measures the `ChatModel` operation at the Spring AI layer and carries model metadata and token usage.
- **The HTTP span** measures each HTTP attempt to OpenAI/Anthropic, including method, URI, status, and exception tags.
- For sync calls, the HTTP span is nested under the model span. Default Anthropic streaming preserves this relationship as well.
- OpenAI streaming records the HTTP span without parenting it under the model span because the async SDK switches threads and loses the observation context. Anthropic streaming with a custom async client also has an exception.
- `traceparent` allows downstream gateways/providers to continue the trace if they support W3C propagation and export to a compatible backend.

Pick the right span layer to read latency, retries, and errors; preserve the distinction between a model operation, an HTTP attempt, and a user request. When you combine traces with retrieval, tool execution, datasets, and relevance/fact-checking results, you can determine whether an issue lies in HTTP infrastructure, the SDK/provider, orchestration, or content quality.

## References

- [Spring AI 2.1.0 Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): `gen_ai.client.operation`, HTTP observations, OpenAI streaming parent-child limitation, trace attributes.
- [Spring AI 2.1.0 Reference — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): `okhttp.requests`, `traceparent`, OpenAI streaming async context, connection pool metrics, and HTTP client customizers.
- [Spring AI 2.1.0 Reference — Anthropic Chat](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html): sync/streaming parent-child, custom async client, server-side spans, W3C propagation, and HTTP client customizers.
- [Spring Boot Reference — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, propagation, and sampling.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` header format and trace context propagation rules.
