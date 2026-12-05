# Checking SDK and HTTP Client Instrumentation Changes

After upgrading Spring AI, the model latency dashboard still receives data, yet traces no longer show the same span tree as before. Some OpenAI requests show `gen_ai.client.operation` and `okhttp.requests` disconnected; a `RestClient.Builder` customizer no longer affects Anthropic; retries increase the number of HTTP attempts without a matching increase in model calls. These changes can occur when a provider switches from a Spring-managed HTTP client to its own Java SDK.

This lesson guides you through **checking SDK and HTTP client instrumentation changes when upgrading Spring AI**. We will distinguish model observations from HTTP attempt observations, compare the OpenAI and Anthropic SDK transitions, verify `traceparent` and parent-child spans, configure OkHttp customizers, distinguish them from Spring Boot's `RestClient`/`WebClient`, and build compatibility tests to detect lost traces or double-counted latency.

This lesson belongs to the **Upgrades** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI applications using datasets, relevancy, fact checking, and testing RAG/tool workflows; while measuring metrics, traces, cost, and latency across prompt, model, and pipeline versions. Layer-accurate instrumentation helps separate Spring AI processing time, HTTP transport time, retries, network overhead, and provider processing time.

> **Rule:** a single model call can produce one model observation and multiple HTTP attempt observations. Check the provider's actual transport before configuring tracing or adding interceptors.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish model-level observations, SDK HTTP observations, and Spring HTTP client observations.
2. Identify transport changes when OpenAI and Anthropic switch to official Java SDKs.
3. Understand the roles of `gen_ai.client.operation`, `okhttp.requests`, and `http.client.requests`.
4. Verify `traceparent` propagation over HTTP and proper span parent attachment.
5. Choose the right customizer for the OkHttp SDK client, `RestClient`, or `WebClient`.
6. Avoid creating duplicate HTTP spans/metrics alongside Spring AI's built-in instrumentation.
7. Assess the impact of streaming, async execution, retries, timeouts, and connection pools.
8. Audit dependency, constructor, and property changes after migration.
9. Write integration tests for model success/failure, HTTP attempts, and trace propagation.
10. Build an instrumentation upgrade checklist in CI/CD.

## 2. Multi-Layer Instrumentation Architecture

A single model call can traverse several layers:

~~~text
HTTP request to the application
        |
        v
ChatClient / Advisor
        |
        v
gen_ai.client.operation
        |
        v
Provider Java SDK
        |
        v
okhttp.requests
        |
        v
AI provider / gateway / proxy
~~~

In this diagram:

- `ChatClient` and `Advisor` measure time at the framework layer;
- `gen_ai.client.operation` measures one `ChatModel.call()` or `ChatModel.stream()` invocation;
- `okhttp.requests` measures each HTTP attempt made by the OpenAI/Anthropic SDK;
- An HTTP server span at the provider or gateway can join the trace if it receives `traceparent`.

If the application also calls a separate REST service using `RestClient` or `WebClient`, that request can produce an independent `http.client.requests` observation.

### 2.1. Model Spans and HTTP Spans Answer Different Questions

| Observation | Scope | Used to Answer |
|---|---|---|
| `gen_ai.client.operation` | Entire model call | How long did one `ChatModel.call/stream` take? |
| `okhttp.requests` | One HTTP request/attempt to the provider | Which HTTP request was slow, failed, or retried? |
| `http.client.requests` | One exchange via Spring `RestClient`, `WebClient`, `RestTemplate` | How long did a REST call made by the app take? |
| `spring.ai.chat.client` | `ChatClient` pipeline | How long did advisors, prompt preparation, and framework steps take? |

A model observation can encompass serialization, SDK processing, HTTP calls, retry/backoff, and response mapping. An HTTP observation measures the transport request/response exchange. Do not sum the two timers into a total latency because they cover overlapping intervals.

### 2.2. One Model Call Can Have Multiple HTTP Attempts

When the SDK retries a request, Spring AI still performs only one model call at the application layer, while the HTTP client may send multiple attempts. Each attempt is recorded under `okhttp.requests`.

This is useful when analyzing:

- Provider returns `429` and a later attempt succeeds;
- A request times out or hits a connection error;
- Backoff prolongs the model operation;
- SDK retries or proxy retries inflate request counts;
- One model span has multiple HTTP child spans.

Do not substitute `okhttp.requests` counts for model call counts. Keep both metrics and compare them over the same time window.

## 3. Key Migration Milestones

| Milestone | Change | Instrumentation Impact |
|---|---|---|
| Spring AI 2.0.0-M3 | `spring-ai-anthropic` moves to the official `anthropic-java` SDK, replacing custom `RestClient`/`WebClient` implementations | HTTP transport switches to an OkHttp-backed SDK client with its own observations |
| Spring AI 2.0.0-M5 | `spring-ai-openai` moves to the official `openai-java` SDK for Chat, Embeddings, Image, Audio Speech, Audio Transcription, and Moderation | Spring AI uses an OkHttp-backed transport with Micrometer HTTP observations |
| Spring AI 2.0.x/2.1.x | Provides `OpenAiHttpClientBuilderCustomizer` and `AnthropicHttpClientBuilderCustomizer` | Configures interceptors/proxies/SSL/dispatchers at the SDK transport layer |
| Spring Boot 3.4.2 | When no HTTP client library is on the classpath, the default request factory may switch from `SimpleClientHttpRequestFactory` to `JdkClientHttpRequestFactory` | Customizations or assumptions about the old HTTP implementation must be verified |
| Spring Boot 3.x/4.x | Actuator instruments `RestClient`, `WebClient`, `RestTemplate` via auto-configured builders | Spring HTTP client observations can still run alongside SDK observations |

### 3.1. OpenAI: Official SDK Starting in 2.0.0-M5

Starting with Spring AI 2.0.0-M5, the `spring-ai-openai` module uses the official `openai-java` SDK for OpenAI models. For typical users of `spring-ai-openai`, properties prefixed with `spring.ai.openai.*`, builders, and options are preserved.

The older modules `spring-ai-openai-sdk` and `spring-ai-azure-openai` were removed. Migration requires:

- Using the `spring-ai-openai` module and `spring-ai-starter-model-openai` starter;
- Migrating classes with the `Sdk` suffix to their counterparts in the current OpenAI module;
- For legacy Azure OpenAI, moving to the current OpenAI module and adjusting classes/configuration accordingly;
- Checking HTTP customizers because the transport is now an OkHttp-based SDK client.

### 3.2. Anthropic: Official SDK Starting in 2.0.0-M3

`spring-ai-anthropic` moved from custom `RestClient`/`WebClient` implementations to `com.anthropic:anthropic-java`.

High-level APIs `ChatClient`, `ChatModel.call(Prompt)`, and `ChatModel.stream(Prompt)` keep their signatures. Key details to note:

- `AnthropicApi` and its nested DTOs were removed;
- Public constructors taking `AnthropicApi` were removed; use `AnthropicChatModel.builder()`;
- The new SDK brings `okhttp` into the dependency graph;
- With the current Anthropic Java SDK 3.x, API keys use `Authorization: Bearer` instead of `X-Api-Key`; update proxies, interceptors, and header allowlists that relied on the old header;
- Retries moved from `RetryTemplate` to SDK `maxRetries`;
- Custom HTTP transport is configured via `AnthropicHttpClientBuilderCustomizer`.

Applications using only `ChatClient` or `ChatModel` usually do not need to change call sites. However, customizers or interceptors previously attached to Anthropic's `RestClient`/`WebClient` will no longer automatically configure the new SDK transport.

Call raw `AnthropicClient` directly only when you need an endpoint not yet supported by `AnthropicChatModel`. The raw SDK path sits outside the Spring AI framework: no `gen_ai.client.operation`, no `ChatClient` pipeline, and no provider-neutral `ChatModel`. If you keep this path, configure observations and HTTP tracing for that client yourself.

### 3.3. Spring Boot 3.4.2 Changes Default HTTP Request Factory

Spring AI's upgrade notes when updating dependency management to Spring Boot 3.4.2 warn that if no HTTP client library is on the classpath, Boot may select `JdkClientHttpRequestFactory` instead of `SimpleClientHttpRequestFactory`.

If an application needs to retain the old implementation, the documentation specifies:

~~~yaml
spring:
  http:
    client:
      factory: simple
~~~

Do not apply this property merely to make tracing work. First inspect the actual request factory, dependency tree, timeouts, TLS, proxies, and client observations in use.

## 4. Provider SDK and HTTP Transport Matrix

| Provider | Legacy Line | Verified New Line | HTTP Transport/Observation |
|---|---|---|---|
| OpenAI | Pre-official-SDK implementation | `openai-java` from 2.0.0-M5 | Spring AI OkHttp client, `okhttp.requests` |
| Anthropic | Custom `RestClient`/`WebClient` | `anthropic-java` from 2.0.0-M3 | Spring AI OkHttp client, `okhttp.requests` |
| App calling REST directly | `RestClient`, `WebClient`, `RestTemplate` | Remains Spring HTTP clients if the app keeps using them | `http.client.requests` when `ObservationRegistry` is configured |
| Custom SDK/client created outside Spring AI | Depends on SDK | Depends on client setup | Does not get Spring AI wrapper instrumentation by default; verify separately |

An important point: Spring Boot's `RestClient.Builder` and `WebClient.Builder` configure only clients built from those builders. They do not automatically intercept the OkHttp client inside the OpenAI/Anthropic SDKs.

## 5. Two Observations for OpenAI and Anthropic

The Spring AI 2.1 reference documents two observation layers for OpenAI and Anthropic chat models:

| Layer | Observation Name | Key Data |
|---|---|---|
| Chat model | `gen_ai.client.operation` | Model operation, request parameters, response metadata, and token usage |
| HTTP | `okhttp.requests` | HTTP method, URI, status code, exception, and trace propagation |

In a Spring Boot app with `spring-boot-starter-actuator` plus an OpenTelemetry or Brave tracing bridge, both layers are wired automatically. The application does not need to manually attach an OkHttp observation interceptor.

For applications not using Spring Boot auto-configuration, pass `ObservationRegistry` to the model builder:

~~~java
OpenAiChatModel openAiChatModel = OpenAiChatModel.builder()
        .options(openAiOptions)
        .observationRegistry(observationRegistry)
        .build();

AnthropicChatModel anthropicChatModel = AnthropicChatModel.builder()
        .options(anthropicOptions)
        .observationRegistry(observationRegistry)
        .build();
~~~

`ObservationRegistry` must be configured with appropriate handlers to emit metrics/traces. If `ObservationRegistry.NOOP` is used, HTTP observations will not record telemetry.

### 5.1. What Does the HTTP Span Contain?

An HTTP observation can provide:

- Request method and host/URI;
- HTTP status or exception;
- Duration of each HTTP attempt;
- Outbound trace context propagated via `traceparent`.

Do not turn full URLs with query strings or user data into metric labels. Prefer method, client name, status/outcome, and bounded-cardinality URI templates.

### 5.2. Connection-Pool Metrics Are Optional

Spring AI can bind OkHttp connection-pool gauges:

- Metric: `okhttp.pool.connection.count`;
- `state=active|idle`;
- `client.kind=sync|async`.

These gauges assist with capacity and connection-reuse analysis and are not required for per-request spans.

Example enabling them for chat models:

~~~yaml
spring:
  ai:
    openai:
      chat:
        connection-pool-metrics-enabled: true
    anthropic:
      chat:
        connection-pool-metrics-enabled: true
~~~

Pool gauges are disabled by default. Enable them only when analyzing connection pools; check cardinality and distinguish sync/async clients when multiple models are active.

## 6. Trace Propagation and Parent-Child Relationships

### 6.1. Normal Flow

For synchronous OpenAI calls and Anthropic calls using default clients, traces typically follow this hierarchy:

~~~text
application request span
  └── gen_ai.client.operation
        └── okhttp.requests
              └── provider-side span (if supported by provider)
~~~

Spring AI attaches `traceparent` to outbound HTTP requests so an AI gateway, proxy, or provider can link server-side spans to the same trace.

### 6.2. OpenAI Streaming Parent-Linkage Limitation

For OpenAI synchronous calls, `okhttp.requests` is nested under `gen_ai.client.operation`.

For OpenAI streaming calls, the HTTP span is still recorded, the timer is still exported, and `traceparent` is still sent outbound. However, the HTTP span is not parented under the chat-model span because SDK async streaming switches execution onto `ForkJoinPool.commonPool()`, losing the observation context across the thread boundary.

When investigating OpenAI streaming:

- Do not assume HTTP instrumentation is broken just because the span lacks the expected parent;
- Search `okhttp.requests` by host `api.openai.com`;
- Correlate with `gen_ai.client.operation` via trace ID or timestamp;
- Re-verify when upgrading the SDK since upstream may update context propagation.

### 6.3. Anthropic Streaming and Custom Async Clients

With the default Anthropic client, `okhttp.requests` is nested under `gen_ai.client.operation` for both `call()` and `stream()`.

If the application supplies a custom async client via `AnthropicChatModel.builder().anthropicClientAsync(...)`, Spring AI uses that client, though HTTP observations may not nest under the chat-model observation. When replacing the default client, verify both the observation registry and parent-child linkage.

### 6.4. Anthropic SDK-Native Spans

The Anthropic Java SDK can emit its own OpenTelemetry spans. Spring AI disables SDK-native tracing on clients it creates itself because `gen_ai.client.operation` and `okhttp.requests` already provide two observation layers.

If the application constructs its own Anthropic client and passes it to the model, that client's SDK tracing settings remain active. Check the trace backend to avoid recording the same HTTP attempt through both SDK-native spans and Micrometer HTTP observations.

The Anthropic API can emit server-side spans and link them via `traceparent`. This depends on the backend/provider supporting W3C trace context; Claude Platform on AWS does not currently read `traceparent` according to the verified reference.

If server-side spans do not appear, check sampling before concluding propagation failed: Spring Boot samples 10% of requests by default, controlled by `management.tracing.sampling.probability`. The Anthropic API honors the sampled flag in `traceparent`; if your app emits only B3, add W3C propagation, e.g., `management.tracing.propagation.type=w3c,b3`.

## 7. Proper Customizers for OkHttp SDK Clients

Once providers move to official SDKs, use Spring AI's customizers to configure HTTP transport.

### 7.1. OpenAI

Package:

~~~java
org.springframework.ai.openai.http.okhttp.OpenAiHttpClientBuilderCustomizer
~~~

Spring AI uses a shared builder for OpenAI models including chat, embedding, image, audio, and moderation. Customizers are applied in `@Order`/`Ordered` order after Spring AI defaults.

Example attaching a header for internal routing:

~~~java
import okhttp3.Request;

import org.springframework.ai.openai.http.okhttp.OpenAiHttpClientBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OpenAiHttpConfiguration {

    @Bean
    OpenAiHttpClientBuilderCustomizer openAiRequestHeaderCustomizer() {
        return builder -> builder.interceptor(chain -> {
            Request request = chain.request().newBuilder()
                    .header("X-Client-Source", "spring-ai")
                    .build();
            return chain.proceed(request);
        });
    }
}
~~~

Use this hook for authentication, custom propagation headers, proxies, TLS, hostname verification, connection pools, or executors. Never log request bodies or `Authorization` headers.

### 7.2. Anthropic

Package:

~~~java
org.springframework.ai.anthropic.http.okhttp.AnthropicHttpClientBuilderCustomizer
~~~

Example:

~~~java
import okhttp3.Request;

import org.springframework.ai.anthropic.http.okhttp.AnthropicHttpClientBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AnthropicHttpConfiguration {

    @Bean
    AnthropicHttpClientBuilderCustomizer anthropicRequestHeaderCustomizer() {
        return builder -> builder.interceptor(chain -> {
            Request request = chain.request().newBuilder()
                    .header("X-Client-Source", "spring-ai")
                    .build();
            return chain.proceed(request);
        });
    }
}
~~~

Two differences to remember:

1. The Anthropic customizer is invoked twice per `AnthropicChatModel`: once for the sync client and once for the async client. Implementations must be idempotent; do not put one-time side effects inside this callback.
2. Customizers in a Spring context apply according to `@Order`/`@Priority` after defaults. When building the model manually, registration order is preserved and Spring annotations do not apply automatically.

### 7.3. Do Not Attach a Second Observation Interceptor for the Same Request

Spring AI already attaches `OkHttpObservationInterceptor` to the OpenAI/Anthropic transport wrapper to emit HTTP observations, spans, metrics, and `traceparent`.

Application customizers should only add needed cross-cutting concerns such as auth, routing, redaction, or safe metadata logging. Adding another interceptor that creates observations for the same exchange can produce two HTTP spans/metrics per request.

## 8. Spring Boot RestClient, WebClient, and RestTemplate

Spring Boot Actuator manages instrumentation for:

- `RestTemplateBuilder`;
- `WebClient.Builder`;
- `RestClient.Builder`.

The default observation is named `http.client.requests`. To get metrics/traces and trace propagation, inject the auto-configured builder and build the client from it.

Example:

~~~java
@Configuration
class InternalHttpClientConfiguration {

    @Bean
    RestClient internalRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.internal")
                .build();
    }
}
~~~

If you call `RestClient.create()` or `WebClient.create()` directly, you bypass the auto-configured builder's customizations. For manually constructed clients, configure `ObservationRegistry` and trace propagation explicitly; otherwise, HTTP observations may become no-ops or traces may not cross the network.

### 8.1. Distinguishing the Three Observation Names

| Observation | Where Created | When It Appears |
|---|---|---|
| `gen_ai.client.operation` | Spring AI model layer | Calling ChatModel |
| `okhttp.requests` | Spring AI SDK HTTP wrapper | OpenAI/Anthropic SDK sends each HTTP attempt |
| `http.client.requests` | Spring Framework/Boot HTTP client | App uses RestClient/WebClient/RestTemplate with ObservationRegistry |

Do not rename or merge these three observations simply because all three represent outbound HTTP/model requests. They have distinct boundaries and measurement goals.

### 8.2. HTTP Tag Cardinality

Spring Framework HTTP client observations include low-cardinality keys such as:

- `method`;
- `uri` template;
- `client.name`;
- `status`;
- `outcome`;
- `error`.

`http.url` is a high-cardinality key. Avoid using full URLs, query parameters, request IDs, or user IDs as metric labels. Even on traces, check whether URLs contain tokens or private data.

## 9. Retries, Timeouts, and Connection Pools

Instrumentation should reflect retries at the proper layer.

| Provider | Documented Default Timeout | Default Retry / Configuration Point |
|---|---|---|
| OpenAI | `spring.ai.openai.timeout`: 60 seconds | `spring.ai.openai.max-retries`: 3; `spring.ai.retry.max-attempts`: 10 at the model retry layer |
| Anthropic | `spring.ai.anthropic.timeout`: 60 seconds | `spring.ai.anthropic.max-retries`: 2; SDK handles retries instead of `RetryTemplate` |

### 9.1. Anthropic: RetryTemplate Moved to the SDK

Before the SDK migration, the Anthropic module took a `RetryTemplate` in its constructor. After migration, retries are managed by the SDK via `maxRetries`; the builder no longer accepts `retryTemplate`.

Property:

~~~yaml
spring:
  ai:
    anthropic:
      max-retries: 2
      timeout: 60s
~~~

If the application has a `RetryTemplate` bean dedicated solely to legacy Anthropic, audit and remove that wiring. Do not add a new retry wrapper before checking which errors the SDK already retries.

### 9.2. OpenAI: Check Both Retry Configurations

The OpenAI reference includes both `spring.ai.openai.max-retries` for the client SDK and `spring.ai.retry.*` for retries at the Spring AI model layer.

These two settings sit at different layers. When upgrading or changing retry policy:

- Verify effective configuration after binding;
- Identify which layer retries which HTTP errors;
- Measure `okhttp.requests` count per `gen_ai.client.operation`;
- Set overall timeouts aligned with attempt counts and backoff;
- Avoid simultaneous uncoordinated retries across application, SDK, proxy, and gateway.

Do not infer the number of HTTP attempts from a single `max-retries` property alone; observe actual requests in tests with 429, 5xx, and timeout errors.

### 9.3. Connection-Pool Metrics and Executors

OpenAI/Anthropic can bind connection-pool gauges when supplied with a `MeterRegistry`. Active/idle gauges help distinguish whether rising model latency comes from slow provider processing or client pool saturation.

If you supply a custom `ExecutorService` to the OkHttp dispatcher, the application owns its lifecycle and shutdown. Do not allocate a new executor per request; manage it with the model/client lifecycle.

## 10. Instrumentation Migration Workflow

1. **Inventory providers:** list models, starters, SDK versions, HTTP client implementations, and where clients are built.
2. **Check the dependency tree:** look for `openai-java`, `anthropic-java`, OkHttp, Spring Web/WebFlux, Micrometer, and tracing bridges.
3. **Compare versions:** determine Spring AI before/after M3/M5 and the Spring Boot version.
4. **Migrate provider modules:** use `spring-ai-openai` instead of legacy OpenAI SDK/Azure modules; switch Anthropic to the new builder if instantiated manually.
5. **Choose the right customization hook:** OkHttp customizer for SDK clients; Boot builder/customizer for RestClient/WebClient.
6. **Verify ObservationRegistry:** confirm Boot auto-configuration or pass the registry when constructing models manually.
7. **Inspect the trace tree:** verify model span, HTTP span, trace ID, and outbound `traceparent`.
8. **Check streaming:** test sync and streaming separately; account for the OpenAI streaming parent-child caveat.
9. **Check retries/timeouts:** measure HTTP attempts and total model latency on retryable errors.
10. **Check connection pools:** enable gauges only when capacity analysis is needed.
11. **Eliminate duplicate instrumentation:** do not add an OkHttp observation interceptor when the wrapper already provides one.
12. **Canary rollout:** compare model latency, HTTP latency, error rate, retry count, and trace completeness before full rollout.

## 11. Compatibility Test Matrix

Build fixtures using a mock server or provider-compatible test server. Do not call production endpoints to test span creation.

| Test | Scenario | Expected Outcome |
|---|---|---|
| **TC01 — Model observation** | Call OpenAI ChatModel | `gen_ai.client.operation` recorded |
| **TC02 — HTTP observation** | OpenAI sync call | `okhttp.requests` recorded |
| **TC03 — Anthropic model observation** | Call Anthropic ChatModel | `gen_ai.client.operation` recorded |
| **TC04 — Anthropic HTTP observation** | Anthropic sync call | `okhttp.requests` recorded |
| **TC05 — Parent-child OpenAI sync** | OpenAI synchronous call | HTTP span is a child of the model span |
| **TC06 — OpenAI streaming** | OpenAI stream call | HTTP span exists; verify parent-link caveat and trace ID |
| **TC07 — Anthropic streaming** | Anthropic stream with default client | HTTP span nests under model span |
| **TC08 — Custom Anthropic async** | Inject custom async client | Verify observations and parent linkage of the custom client |
| **TC09 — Trace propagation** | Send request through mock gateway | Valid `traceparent` header present |
| **TC10 — SDK OTel spans** | Use default Anthropic client | No duplicate SDK-native spans outside Spring AI observations |
| **TC11 — Custom SDK client** | Inject client with SDK tracing enabled | Detect and resolve span duplication |
| **TC12 — Boot RestClient** | Build client from `RestClient.Builder` bean | `http.client.requests` and trace propagation work |
| **TC13 — Boot WebClient** | Build client from `WebClient.Builder` bean | `http.client.requests` and trace propagation work |
| **TC14 — Direct create** | Use `RestClient.create()` or `WebClient.create()` | Confirm customizers/observations are not automatically applied |
| **TC15 — Non-Boot registry** | Manually build model with `ObservationRegistry` | Both model and HTTP observations recorded |
| **TC16 — Retry 429** | Provider returns 429 then succeeds | HTTP attempts recorded individually; single model operation recognized |
| **TC17 — Retry 5xx** | Provider returns 503 | Retries follow policy and record error tags |
| **TC18 — Timeout** | Mock server does not respond | Timeout/error recorded at the proper layer |
| **TC19 — Connection pool** | Enable pool metrics | Active/idle gauges and client kind present |
| **TC20 — Customizer order** | Multiple customizers | Execution order honors `@Order`/registration |
| **TC21 — Anthropic idempotence** | Single model builds sync and async clients | Customizer handles two invocations cleanly |
| **TC22 — Interceptor duplication** | Attach custom interceptor | No second HTTP observation emitted |
| **TC23 — HTTP tag cardinality** | Requests with varying query parameters | No high-cardinality metric labels created |
| **TC24 — Dependency migration** | Build with new Spring AI BOM | Legacy `spring-ai-openai-sdk`/`spring-ai-azure-openai` modules absent |
| **TC25 — Boot request factory** | Upgrade to Spring Boot 3.4.2 | Actual request factory and timeout/TLS verified |
| **TC26 — End-to-end trace** | Request through ChatClient, model, HTTP client, and gateway | Trace ID, parent-child links, and attempt counts align |

### 11.1. Assertions to Include in CI

- One model call produces one model-level observation;
- Each HTTP attempt is recorded exactly once;
- `traceparent` is present on outbound requests;
- The OpenAI streaming caveat is accounted for in expected trace topology;
- No metric labels contain full URLs or request identifiers;
- Retry/timeout behavior does not silently shift after upgrading SDKs;
- Customizers do not add duplicate instrumentation;
- Dependency tree contains no removed legacy SDK modules.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `RestClientCustomizer` to configure Anthropic post-migration | Does not affect OkHttp inside the SDK | Use `AnthropicHttpClientBuilderCustomizer` |
| Using `WebClient.Builder` to configure OpenAI SDK | Does not affect OpenAI OkHttp transport | Use `OpenAiHttpClientBuilderCustomizer` |
| Assuming absence of `http.client.requests` means no HTTP instrumentation | Misses `okhttp.requests` | Check observations per transport |
| Adding model timer and HTTP timer | Double-counts latency | Separate model boundary from individual HTTP attempts |
| Manually adding `OkHttpObservationInterceptor` | Duplicate spans/metrics | Rely on Spring AI's built-in instrumentation |
| Assuming all streaming spans have parents | Misinterprets trace trees | Check async context propagation per provider |
| Omitting `ObservationRegistry` on manual model construction | No telemetry emitted | Pass the registry to the builder |
| Using `RestClient.create()` expecting Boot propagation | Traces are not propagated automatically | Inject the auto-configured builder |
| Removing legacy retries without testing SDK retries | Attempt counts and latency change | Test 429/5xx/timeout after migration |
| Passing a custom executor without lifecycle management | Thread leaks or shutdown errors | Tie executor lifecycle to the client/model |
| Enabling verbose SDK debug logging in production | Can expose request metadata/content | Limit scope, redact, and disable after debugging |

## 13. Pre-Merge Checklist

- [ ] Identified the actual transport used by each provider.
- [ ] OpenAI module uses official `openai-java` per target release line.
- [ ] Anthropic module uses official `anthropic-java` and the new builder.
- [ ] No remaining imports of `AnthropicApi` or removed constructors.
- [ ] No remaining legacy `spring-ai-openai-sdk` and `spring-ai-azure-openai` modules.
- [ ] OkHttp customizers used for OpenAI/Anthropic SDK transport.
- [ ] RestClient/WebClient customizers used only for their corresponding Spring HTTP clients.
- [ ] ObservationRegistry wired across both model and HTTP layers.
- [ ] No duplicate HTTP observation interceptors added alongside Spring AI.
- [ ] Trace propagation verified via `traceparent`.
- [ ] Streaming spans verified per provider.
- [ ] Retries, timeouts, and HTTP attempt counts verified.
- [ ] Connection-pool metrics enabled only when needed.
- [ ] Anthropic customizers are idempotent.
- [ ] Dependency tree and HTTP request factory checked after Boot upgrade.

## 14. Practice Exercises

### Exercise 1 — `http.client.requests` Disappeared

After upgrading Spring AI, the dashboard no longer shows `http.client.requests` for OpenAI. Which observation should you look for and why?

### Exercise 2 — Customizer Has No Effect

A `RestClientCustomizer` bean adds a header to every REST request, yet the header is missing from Anthropic API calls after upgrading. Identify the transport and the right customizer.

### Exercise 3 — Summing Latency

A single `gen_ai.client.operation` has three `okhttp.requests` spans. Should you add the three HTTP durations to the model duration to compute end-to-end latency? Explain.

### Exercise 4 — OpenAI Streaming

The HTTP span is recorded and `traceparent` is sent, yet the HTTP span does not have the model span as its parent. Is HTTP instrumentation broken? State the root cause.

### Exercise 5 — Anthropic SDK Tracing

Spring AI already emits `okhttp.requests`, yet traces also show spans from the Anthropic SDK. What should you inspect regarding client creation and SDK tracing settings?

### Exercise 6 — Retries After Migration

Previously the app passed a `RetryTemplate` to `AnthropicChatModel`. After upgrading, the builder no longer has that method. Where do you configure retries now?

### Exercise 7 — RestClient Without Traces

A `RestClient` created via a static factory fails to propagate trace IDs. Why did Boot auto-configuration not apply? How do you fix it?

### Exercise 8 — Connection Pool

You notice model latency rising even though HTTP status remains 200 and provider processing time is steady. What can connection-pool gauges help investigate?

### Exercise 9 — Anthropic Customizer Runs Twice

A customizer registers an external listener or initializes state each time the callback runs. Why can this cause duplicate side effects? How should you redesign it?

### Exercise 10 — Removed SDK Modules

A project uses `spring-ai-starter-model-openai-sdk` and `spring-ai-starter-model-azure-openai`. Describe the migration path and what to verify in the dependency tree.

### Suggested Answers

1. Look for `okhttp.requests`; the OpenAI SDK transport uses its own OkHttp wrapper, whereas `http.client.requests` applies to Spring `RestClient`/`WebClient`/`RestTemplate`.
2. The Anthropic SDK has used OkHttp since 2.0.0-M3. Use `AnthropicHttpClientBuilderCustomizer`.
3. No. The model observation spans the entire model call; HTTP observations represent attempts inside that window. Adding them double-counts latency.
4. Not necessarily. OpenAI async streaming jumps onto `ForkJoinPool.commonPool()`, losing the observation context for parent linkage, while the HTTP span and `traceparent` are still produced.
5. Check whether a custom client is injected into the model. Spring AI disables SDK-native spans on clients it creates, but preserves settings on custom-supplied clients.
6. Use `spring.ai.anthropic.max-retries`/SDK `maxRetries`; the documented default is 2.
7. Static factories bypass the auto-configured builder and therefore miss `ObservationRegistry`/customizers/trace propagation. Inject the `RestClient.Builder` bean and build the client from it.
8. Active/idle connections, connection reuse, pool saturation, and sync vs. async client differences.
9. The Anthropic customizer runs once for the sync client and once for the async client. Move one-time side effects outside the callback or add an idempotent guard.
10. Switch to `spring-ai-starter-model-openai` and `spring-ai-openai`; update Azure class names/configuration and remove the dropped starter/module.

## References

- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): model-level and HTTP-layer observations, span hierarchy, `traceparent`, and streaming caveats.
- [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): OpenAI SDK transition, module removals, Anthropic SDK transition, and Spring Boot 3.4.2 request factory note.
- [Spring AI 2.1.0 — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): `openai-java`, `okhttp.requests`, connection-pool metrics, and `OpenAiHttpClientBuilderCustomizer`.
- [Spring AI 2.1.0 — Anthropic Chat](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html): `anthropic-java`, HTTP observations, SDK spans, custom async clients, and `AnthropicHttpClientBuilderCustomizer`.
- [Spring AI 2.1.0 — Anthropic SDK Migration](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-migration.html): migrating `RestClient`/`WebClient` to the SDK, constructors/builders, and retry migration.
- [Spring AI — OpenAI HTTP Client Customizer Javadocs](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/openai/http/okhttp/OpenAiHttpClientBuilderCustomizer.html): OkHttp client customizer.
- [Spring AI — OpenAI HTTP Client Builder Javadocs](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/openai/http/okhttp/SpringAiOpenAiHttpClient.Builder.html): interceptors, observation registry, meter registry, and pool gauges.
- [Spring AI — Anthropic HTTP Client Customizer Javadocs](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/anthropic/http/okhttp/AnthropicHttpClientBuilderCustomizer.html): callback and idempotency requirement.
- [Spring Boot 3.5 — Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html): `RestClient`, `WebClient`, `RestTemplate` instrumentation and `http.client.requests` metric.
- [Spring Boot 4.2 — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): trace propagation, auto-configured builders, sampling, and span limits.
- [Spring Framework — HTTP Client Observability](https://docs.spring.io/spring-framework/reference/integration/observability.html): `http.client.requests` observation, registry, and low/high-cardinality keys.
- [Micrometer — OkHttp Instrumentation](https://docs.micrometer.io/micrometer/reference/reference/okhttpclient.html): instrumenting OkHttp with Observation.
- [Micrometer — Apache HttpComponents Client Instrumentation](https://docs.micrometer.io/micrometer/reference/reference/httpcomponents.html): illustrates how placing observation before/after retry handlers affects per-attempt measurement; this is an Apache HttpComponents example, not OkHttp configuration.

**Conclusion:** After OpenAI and Anthropic migrated to official Java SDKs, Spring AI instruments both providers' HTTP transport via an OkHttp wrapper. A model call emits `gen_ai.client.operation`, while each HTTP attempt emits `okhttp.requests`; `http.client.requests` remains dedicated to Spring `RestClient`, `WebClient`, and `RestTemplate`. When upgrading, pick the customizer matching the transport, preserve `ObservationRegistry` and `traceparent`, verify streaming/async parent linkage, separate SDK retries from model-layer retries, and avoid duplicate instrumentation. These steps ensure traces accurately reflect model latency, HTTP attempts, and transport errors across Spring AI releases.
