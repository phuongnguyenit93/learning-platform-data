# Error Handling

## Configuring Connection, Read, and Whole-Task Timeouts

A request to a model can spend time across multiple stages: waiting for an available HTTP connection, resolving DNS and establishing TCP/TLS, sending the prompt, waiting for the first response byte, reading subsequent data, or receiving streaming chunks. For a multi-step use case like STT → ChatModel → TTS, total time also includes each model call, retries, and backoff between steps.

If you configure only a single generic timeout without understanding which interval it measures, the application may terminate requests too early or hold resources too long. Spring AI uses different HTTP clients depending on the provider: OpenAI and Anthropic use their own SDKs and HTTP clients; some integrations like Ollama and Mistral use `RestClient` for synchronous calls and `WebClient` for streaming. Therefore, you must identify the right execution layer before setting timeouts.

```mermaid
flowchart TD
    A[Business request] --> B[Task deadline starts]
    B --> C[Wait for connection pool]
    C --> D[Connect timeout]
    D --> E[Send request]
    E --> F[Wait for first response byte]
    F --> G[Read / response inactivity timeout]
    G --> H[Read body or stream chunks]
    H --> I{Completed?}
    I -->|Not yet| G
    I -->|Yes| J[Return result]
    B -. Overall time limit .-> K[Task deadline expires]
    K --> L[Cancel task / return timeout]
```

### 1. Distinguishing Three Types of Timeouts

| Timeout Type | What Interval Does It Measure? | Common Errors on Expiration |
| --- | --- | --- |
| Connection timeout | Time to establish a connection to the server, typically including socket connection phase per transport | DNS/connect failure, connection timeout |
| Read/response timeout | Time waiting for response data or inactivity interval without receiving subsequent data | Read timeout, response timeout, socket timeout |
| Whole-task timeout / deadline | Total time for the entire use case, from start until final result | Task deadline exceeded, request deadline exceeded |

For example, a connection might be established in 200 ms, while the model takes 35 seconds to finish generating a response. In that case, a 3-second connect timeout does nothing to bound generation time; the read/request timeout and task deadline determine whether the request keeps waiting.

Some HTTP clients also have additional limits:

- **Connection-pool acquisition timeout:** time spent waiting for an idle connection from the pool. A request may not have started a network connection yet while already consuming time here.
- **Write timeout:** limit on writing the request body or data to the socket.
- **Call/request timeout:** limit on the total duration of a single HTTP call as defined by the client/SDK, often spanning multiple network phases.
- **Idle timeout:** limit on how long a connection can remain idle. This is typically a proxy, load balancer, or server policy.

Exact names and semantics depend on the library. Never assume `readTimeout`, `responseTimeout`, and `callTimeout` measure the exact same thing.

### 2. Choosing Timeouts Based on Task Characteristics

Do not apply the same timeout to every request. A short question, a long analysis task, image processing, and audio streaming have different latency distributions.

| Task Type | Suggested Connect Timeout | Suggested Read/Response Timeout | Suggested Task Deadline |
| --- | ---: | ---: | ---: |
| Classification or short Q&A | 2–3 seconds | 15–30 seconds | 20–35 seconds |
| Medium document summarization | 2–3 seconds | 30–60 seconds | 45–75 seconds |
| Long analysis or large structured output | 2–3 seconds | 60–120 seconds | 75–150 seconds |
| Voice pipeline STT → LLM → TTS | 2–3 seconds per connection | Per step | 60–120 seconds for the full pipeline |
| Long streaming | 2–3 seconds | Cap inactivity gap between chunks | Per product duration limit |

These numbers are only starting points for experimentation, not Spring AI defaults or provider guarantees. Measure p50, p95, p99, time to first byte, inter-chunk intervals, and total completion times in a real environment, then tune accordingly.

### 3. General HTTP Client Timeout Configuration in Spring Boot 4

Spring Boot 4 provides `spring.http.clients.connect-timeout` and `spring.http.clients.read-timeout` for auto-configured HTTP clients. This is a shared configuration for clients using Spring Boot's HTTP infrastructure and does not automatically apply to every AI provider's proprietary SDK.

```yaml
spring:
  http:
    clients:
      connect-timeout: 3s
      read-timeout: 25s
```

For Spring AI integrations using `RestClient` and `WebClient`, this configuration is a starting point to control connect and read durations. Its scope may include other HTTP clients in the application; if one client needs a different policy, use a dedicated builder or customizer rather than applying it globally.

In Spring AI 2.1.0, documentation states that Ollama and Mistral use `RestClient` for synchronous calls and `WebClient` for streaming. When customizing HTTP clients for these integrations, configure both paths. SDK-based providers such as OpenAI, Anthropic, and Google GenAI use their SDK's HTTP client, not Spring's `RestClient`/`WebClient`, for those requests.

### 4. Timeout Configuration Specific to OpenAI

Spring AI OpenAI uses the `openai-java` SDK with the OkHttp transport. The `spring.ai.openai.timeout` property is the request timeout of the OpenAI client; Spring AI 2.1.0 documentation lists the default as 60 seconds. You can configure SDK retries separately via `spring.ai.openai.max-retries`.

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      timeout: 45s
      max-retries: 1
      chat:
        options:
          model: gpt-4.1-mini
```

`spring.ai.openai.timeout` bounds requests at the SDK client; it is not an independent trio of properties for connect, read, and whole-task timeouts. If different use cases need different timeouts, `OpenAiChatOptions` provides `timeout(Duration)` to override the client timeout for a specific request:

```java
import java.time.Duration;

import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions requestOptions = OpenAiChatOptions.builder()
    .timeout(Duration.ofSeconds(35))
    .build();

String answer = chatClient.prompt()
    .options(requestOptions)
    .user(question)
    .call()
    .content();
```

Per-request timeouts are useful when a single client serves both fast queries and long-running tasks. Ensure `ChatClient` is bound to an OpenAI model; another provider's options cannot override OpenAI's HTTP client configuration.

### 5. Timeout Configuration Specific to Anthropic

Anthropic also uses its own Java SDK and HTTP client. `spring.ai.anthropic.timeout` is the default timeout passed into the shared HTTP client when the model is initialized; Spring AI 2.1.0 documentation lists the default as 60 seconds. It can be overridden per call using `AnthropicChatOptions.timeout()`.

```yaml
spring:
  ai:
    anthropic:
      api-key: ${ANTHROPIC_API_KEY}
      timeout: 50s
      max-retries: 1
      chat:
        model: claude-sonnet-4-6
        max-tokens: 2048
```

Example overriding the timeout for a single request:

```java
import java.time.Duration;

import org.springframework.ai.anthropic.AnthropicChatOptions;

AnthropicChatOptions requestOptions = AnthropicChatOptions.builder()
    .timeout(Duration.ofSeconds(30))
    .build();

String answer = anthropicChatClient.prompt()
    .options(requestOptions)
    .user(question)
    .call()
    .content();
```

Setting a default timeout in the model configuration governs all requests through the client. Per-request timeouts fit use cases with differing SLAs. This timeout still acts at the SDK/client boundary and does not replace an overall application workflow deadline.

### 6. Providers Using RestClient/WebClient Must Configure Both

For providers integrated via Spring HTTP clients, synchronous and streaming calls may travel through two different clients. Spring AI 2.1.0 notes:

| Call Path | HTTP Client | Timeouts to Address |
| --- | --- | --- |
| `.call()` | `RestClient` | Connect, read, and request limits on the request factory |
| `.stream()` | `WebClient` | Connect, response/read inactivity, and application-level stream duration limit |

If you configure only `RestClient`, synchronous requests may behave properly while streams still wait indefinitely or use a different timeout. Conversely, configuring only `WebClient` leaves synchronous calls unbounded.

With Spring Boot 4, a `WebClientCustomizer` can configure a Reactor Netty connector for auto-configured `WebClient.Builder` instances:

```java
import java.time.Duration;

import org.springframework.boot.webclient.WebClientCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.http.client.reactive.ClientHttpConnector;
import reactor.netty.http.client.HttpClient;
import io.netty.channel.ChannelOption;

@Configuration
public class AiWebClientTimeoutConfiguration {

    @Bean
    WebClientCustomizer aiWebClientTimeoutCustomizer() {
        return builder -> {
            HttpClient httpClient = HttpClient.create()
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .responseTimeout(Duration.ofSeconds(20));

            ClientHttpConnector connector =
                new ReactorClientHttpConnector(httpClient);

            builder.clientConnector(connector);
        };
    }
}
```

`CONNECT_TIMEOUT_MILLIS` bounds the connection establishment phase in Reactor Netty. `responseTimeout` bounds the wait interval between data reads at the network layer; it is not a fixed deadline for the entire stream. `WebClientCustomizer` applies application-wide to auto-configured builders, so consider its impact on other HTTP clients.

For `RestClient`, use a `RestClientCustomizer` or configure a `ClientHttpRequestFactory` with suitable connect/read timeouts. Spring Boot 4 also provides `spring.http.clients.*` for a shared policy; create a separate request factory only when a specific client needs a distinct policy.

Example creating a request factory with two separate limits:

```java
import java.time.Duration;

import org.springframework.boot.http.client.ClientHttpRequestFactoryBuilder;
import org.springframework.boot.http.client.HttpClientSettings;
import org.springframework.boot.restclient.RestClientCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiRestClientTimeoutConfiguration {

    @Bean
    RestClientCustomizer aiRestClientTimeoutCustomizer() {
        return builder -> {
            HttpClientSettings settings = HttpClientSettings.defaults()
                .withConnectTimeout(Duration.ofSeconds(3))
                .withReadTimeout(Duration.ofSeconds(25));

            builder.requestFactory(
                ClientHttpRequestFactoryBuilder.detect().build(settings));
        };
    }
}
```

`RestClientCustomizer` also applies to auto-configured builders across the application. If only one provider needs custom timeouts, use narrower scoping or a dedicated builder to avoid unintentionally changing unrelated HTTP clients.

### 7. Customizing Provider SDK HTTP Clients

Not every provider uses Spring Boot's HTTP clients. OpenAI and Anthropic integrations expose dedicated hooks to customize the SDK HTTP client:

| Provider | Hook in Spring AI 2.1.0 | Infrastructure |
| --- | --- | --- |
| OpenAI | `OpenAiHttpClientBuilderCustomizer` | `openai-java` SDK, OkHttp |
| Anthropic | `AnthropicHttpClientBuilderCustomizer` | `anthropic-java` SDK, OkHttp |

These hooks are useful when customizing connection pools, proxies, SSL, hostname verification, interceptors, or dispatchers. Overall request timeouts should prefer the properties/options published by Spring AI (`spring.ai.openai.timeout`, `OpenAiChatOptions.timeout`, `spring.ai.anthropic.timeout`, `AnthropicChatOptions.timeout`). If you need separate connect/read timeout control on OkHttp, check the builder and SDK API for your exact release before configuring; do not assume `spring.http.clients.*` changes OkHttp.

For other SDK-based providers, check that provider's integration documentation on how to set timeouts. An SDK timeout property does not automatically map to `RestClient` or `WebClient` timeouts.

### 8. Per-Request Timeouts vs. Whole-Task Deadlines

An AI request may be only one step in a use case. For instance, a voice assistant has three steps: audio transcription, answer generation, and speech synthesis. If each step is allowed 45 seconds, the whole task can run over two minutes even though no single step exceeded its own timeout.

A **request timeout** bounds a single provider call. A **task deadline** bounds the entire use case and must account for:

- Queuing time in the application or connection pool.
- Data preparation and document retrieval steps.
- Each model/provider call.
- Retries and backoff.
- Data conversion, parsing, and validation.
- Subsequent steps such as TTS or saving results.

Enforce the task deadline in the application service or gateway layer. Before each step, compute the remaining time and avoid starting a new request if the budget is exhausted.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.TimeoutException;

Instant deadline = Instant.now().plus(Duration.ofSeconds(90));

Duration remaining = Duration.between(Instant.now(), deadline);
if (remaining.isNegative() || remaining.isZero()) {
    throw new TimeoutException("Task processing deadline exceeded.");
}

Duration maxProviderWait = Duration.ofSeconds(40);
Duration requestBudget = remaining.compareTo(maxProviderWait) < 0
    ? remaining
    : maxProviderWait;
```

This snippet computes the remaining budget before calling the provider. Pass `requestBudget` into options for providers that support per-request timeouts. After that step finishes, recompute `remaining`; never reuse the stale value because time has elapsed.

### 9. Applying Deadlines to Synchronous Calls

`ChatClient.call()` is a synchronous call. If the application needs to run it inside a reactive pipeline, wrap the blocking operation with `Mono.fromCallable()` and offload it to an appropriate scheduler:

```java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> answer = Mono.fromCallable(() -> chatClient.prompt()
        .user(question)
        .call()
        .content())
    .subscribeOn(Schedulers.boundedElastic())
    .timeout(Duration.ofSeconds(50));
```

`Mono.timeout(...)` imposes a Reactor-level wait limit on the result of a single operation. Set the HTTP client/SDK timeout shorter than or equal to this budget to bound the actual underlying request. Canceling the subscription does not guarantee every SDK or HTTP client immediately aborts in-flight blocking I/O; test cancellation behavior with your specific transport.

Never call `.block()` on WebFlux event-loop threads. If the application uses MVC with synchronous services, you can call `ChatClient.call()` directly while still configuring timeouts on the SDK/HTTP client and enforcing the business request deadline.

### 10. Streaming Timeouts Differ from Complete-Response Timeouts

A stream can run for several minutes and remain valid as long as the model keeps sending chunks. Therefore, distinguish:

- **First-byte/first-chunk timeout:** bounds the wait for the very first chunk.
- **Inter-chunk/read inactivity timeout:** bounds the silence gap between two consecutive chunks.
- **Maximum stream duration:** bounds the total duration of the stream regardless of whether new chunks keep arriving.
- **Client disconnect:** the user closes the connection; the application should cancel the subscription if possible.

Example using `.timeout(Duration)` on a `Flux`:

```java
Flux<String> chunks = chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .timeout(Duration.ofSeconds(15));
```

On a `Flux`, a `Duration`-based timeout applies to the wait for the next signal; whenever a chunk arrives, the timer for the next signal resets. Consequently, this acts as an inter-chunk silence limit, not a total stream duration limit.

To bound total stream duration, use an absolute deadline computed from the start. `take(Duration)` can cut off the stream after the specified duration and complete it; if the product needs to distinguish "model completed" from "application cut off due to deadline," record a separate deadline status before ending the stream. Do not use an inter-chunk timeout in place of a maximum duration.

### 11. Combining Timeouts with Retries

Timeouts and retries must be designed together. If each attempt has a 30-second timeout, the application allows three attempts, and backoff is 2 seconds between attempts, total elapsed time can exceed 90 seconds. When the request deadline is only 60 seconds, later attempts lack budget.

Spring AI does not use a single uniform retry mechanism across all providers:

| Provider/Integration | Retry Mechanism | Primary Configuration |
| --- | --- | --- |
| OpenAI | OpenAI Java SDK retries | `spring.ai.openai.max-retries` or per-model config |
| Anthropic | Anthropic Java SDK retries | `spring.ai.anthropic.max-retries` |
| Ollama, Mistral, and some Spring HTTP client integrations | Spring AI `RetryTemplate` and `ResponseErrorHandler` | `spring.ai.retry.*` |
| Google GenAI | Has `RetryTemplate`, but SDK errors are not mapped into exceptions the template retries | Do not assume SDK errors will be retried; verify release/provider behavior |
| Amazon Bedrock | AWS SDK retry strategy | AWS SDK configuration |

Spring AI 2.1.0 documentation notes `spring.ai.retry.max-attempts` as the number of retries after the first call; a default value of 10 can result in up to 11 calls. OpenAI and Anthropic use their own SDK retries, so do not assume `spring.ai.retry.*` governs them.

Google GenAI deserves special attention: the integration uses the Google SDK and includes a `RetryTemplate`, yet exceptions thrown by the SDK are not converted into the exception types recognized by the default template. Therefore, do not rely on `spring.ai.retry.*` to assume a Google SDK call failure will be retried.

Example bounding retries for integrations that use Spring AI `RetryTemplate`:

```yaml
spring:
  ai:
    retry:
      max-attempts: 2
      backoff:
        initial-interval: 500ms
        multiplier: 2
        max-interval: 2s
```

For OpenAI/Anthropic, set `max-retries` in the provider configuration. Calculate worst-case total time across attempt timeouts and backoff so you do not breach the use-case deadline. Avoid stacking retries across gateway, SDK, Spring AI, and service layers without a shared budget, as actual call counts can multiply.

### 12. Only Retry Recoverable Errors

Retries suit transient failures such as recoverable rate limits, `502`/`503`/`504` gateway errors, or intermittent I/O failures. Do not retry indefinitely on:

- Invalid API keys or missing permissions (401/403).
- Non-existent model ID/deployment.
- Invalid prompt or schema (400).
- Request exceeding size limits or context window.
- User lacking access permission to data.
- Expired task deadline.

Some Spring AI integrations use `TransientAiException` and `ResourceAccessException` to decide whether to retry. `ResourceAccessException` can appear on connection refusals or read timeouts. Non-recoverable errors like `NonTransientAiException` terminate immediately under this mechanism. However, vendor SDKs maintain their own error classifications; read the retry behavior for the provider you use.

Especially with streaming, if the stream has already emitted partial content before failing, retrying the entire request can generate a different answer from scratch, emit duplicate content, or increase cost. Only retry when the client can cleanly handle aborting the prior stream and starting over.

### 13. Combining Timeouts, Token Limits, and Resource Limits

Timeouts are not the only safeguard to bound requests. A model can generate too long because output tokens are uncapped or the prompt carries excessive data. Combine:

- Prompt length and context window limits.
- Output token limits tailored to the use case.
- Candidate count or tool-calling round limits.
- Concurrency limits per provider and tenant.
- Queue depth limits for pending requests.
- Media file size and audio/video duration limits.
- Circuit breakers or bulkheads when the system needs to isolate provider incidents.

Timeouts set too low can cut off legitimate tasks; timeouts set too high can tie up threads, connections, and memory while a provider is sluggish. Choose limits based on observed latency distributions and product SLAs.

### 14. Timeouts at the Controller, Proxy, and Gateway Layers

Outbound HTTP client timeouts differ from the request timeout between the browser and Spring Boot. A request can traverse multiple layers:

```text
Browser
  -> CDN / API Gateway
  -> Load Balancer / Ingress
  -> Spring MVC or WebFlux
  -> Spring AI ChatClient
  -> Provider SDK or RestClient/WebClient
  -> AI Provider
```

Each layer may enforce its own connection timeout, idle timeout, or maximum request duration. If the gateway closes the connection after 60 seconds while the provider client waits 90 seconds, the application may continue processing after the client has already disconnected. Conversely, if the HTTP client times out after 20 seconds while the product allows 60 seconds, requests are aborted prematurely before using their budget.

Align timeouts in a logical hierarchy: the business deadline is the highest ceiling; individual provider call and proxy timeouts fit within the remaining budget; infrastructure idle timeouts must exceed valid periods of silence. For SSE, proxies must be configured not to buffer chunks and not to close connections solely because a stream pauses briefly between events.

### 15. Handling Timeout Errors in the Application

Never return raw stack traces or SDK error messages to users. Classify errors by layer and map them to application errors:

| Technical Error | Suggested Application Error Code | Behavior |
| --- | --- | --- |
| Connect timeout | `AI_PROVIDER_UNREACHABLE` | May perform bounded retry if transient |
| Read/response timeout | `AI_PROVIDER_SLOW` | Terminate request or move to background processing |
| Task deadline expired | `AI_TASK_DEADLINE_EXCEEDED` | Do not start further steps or retries |
| Provider rate limit | `AI_PROVIDER_RATE_LIMITED` | Honor retry-after/backoff if available |
| Client cancels stream | `AI_REQUEST_CANCELLED` | Cancel subscription and release resources |
| Invalid timeout configuration | `AI_CONFIGURATION_ERROR` | Alert operations; do not retry request |

Logs should include correlation ID, provider/model, timeout type, elapsed time, attempt number, and cancellation state. Do not log API keys, full prompts, or sensitive content solely to diagnose timeouts.

### 16. Measuring Timeouts and Latency

A single `request.duration` metric is insufficient to pinpoint whether a bottleneck is connection setup or model generation time. Track:

- Connection pool pending/acquire time if exposed by the client.
- Connect time and DNS/TCP/TLS errors.
- Time to first byte or first token/chunk.
- Inter-chunk interval during streaming.
- Total provider request duration.
- Total task duration and per-step pipeline timings.
- Retry count, backoff duration, and final attempt outcome.
- Streams canceled or terminated due to timeout.
- Token usage and cost if returned in provider metadata.

Spring AI 2.1.0 includes model-level observations; some provider SDKs also emit HTTP-level observations. Use Actuator and Micrometer tracing to link spans by correlation/trace ID. Do not collapse retry durations into one aggregate figure without recording attempt counts, because a 5-second request with three retries behaves very differently from a 15-second model call.

### 17. Testing Timeouts Intentionally

You do not need to call a real model to test every scenario. Use a mock HTTP server or configurable-latency test server to reproduce failures:

| Scenario | How to Simulate | What to Verify |
| --- | --- | --- |
| Cannot connect | Closed port or connection refused | Connect timeout/connection refused is classified accurately |
| Connects but sends no headers | Server accepts socket then stalls | Request/read timeout terminates per config |
| Sends headers then stops body | Server sends partial response then holds socket | Read inactivity timeout triggers |
| Stream emits chunks slowly | Send chunks spaced longer than limit | Inter-chunk timeout activates |
| Continuous stream runs too long | Send chunks steadily | Maximum stream duration is still enforced |
| Multiple retries | Return 503 or I/O error N times | Attempt count and backoff obey policy |
| Multi-step task | Slow down each STT/LLM/TTS step | Overall deadline stops subsequent steps |
| Client cancels request | Close connection or cancel subscription | Upstream cancellation and cleanup are observed |

For service unit tests, mock `ChatClient` to verify deadlines and error mapping. For HTTP integration tests, use a mock server to validate transport timeouts. Against real providers, run only targeted smoke tests with short timeouts and low budgets; do not burn paid API calls to simulate every network failure.

### 18. Example Timeout Design for a Use Case

Suppose a Q&A endpoint has a 40-second SLA. You can allocate the budget as follows:

| Component | Budget |
| --- | ---: |
| Validation and data loading | 2 seconds |
| Connection wait and HTTP setup | 3 seconds |
| Model request | 28 seconds |
| Parsing, validation, and response creation | 3 seconds |
| Orchestration buffer | 4 seconds |
| **Total** | **40 seconds** |

This allocation is the deadline for the use case, not a setting of 40 seconds on every layer. Connect timeout must stay short to detect unreachable endpoints quickly; the model request gets a larger budget; the service halts the entire workflow once the 40-second deadline expires. If retries are enabled, attempt durations and backoff must be subtracted from the remaining budget.

### 19. Pre-Release Checklist

- [ ] Identified whether the provider uses a proprietary SDK or `RestClient`/`WebClient`.
- [ ] Configured connect timeout and read/response timeout on the appropriate HTTP client.
- [ ] For OpenAI/Anthropic, configured request timeout via properties or provider options.
- [ ] For providers using `RestClient` and `WebClient`, configured both synchronous calls and streaming.
- [ ] Distinguished inter-chunk inactivity timeout from maximum stream duration.
- [ ] Enforced a whole-task deadline in the application service or gateway.
- [ ] Ensured each step's timeout does not exceed the remaining task deadline.
- [ ] Bounded retries, applied them only to recoverable errors, and avoided unbounded multi-layer stacking.
- [ ] Accounted for total attempt durations plus backoff within the budget.
- [ ] Configured token, concurrency, queue, and resource limits.
- [ ] Aligned proxy/load balancer/server timeouts with application timeouts.
- [ ] Added metrics for connect time, first chunk, read gaps, total duration, retries, and cancellations.
- [ ] Tested connection refusal, delayed responses, slow streams, task deadlines, and client cancellations.

### References

- [Spring AI 2.1.0 — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI 2.1.0 — Anthropic Chat](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html)
- [Spring AI 2.1.0 — ChatClient API and Implementation Notes](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 — Retry](https://docs.spring.io/spring-ai/reference/resilience/retry.html)
- [Spring AI 2.1.0 — Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html)
- [Spring AI 2.1.0 — Mistral AI Chat](https://docs.spring.io/spring-ai/reference/api/chat/mistralai-chat.html)
- [Spring Boot 4.0 — Calling REST Services](https://docs.spring.io/spring-boot/4.0/reference/io/rest-client.html)

### Summary

Connection timeout bounds connection establishment; read/response timeout bounds waiting for data or silence gaps between reads; task deadline bounds the whole use case. In Spring AI 2.1.0, OpenAI and Anthropic have SDK-specific timeouts, while integrations using `RestClient`/`WebClient` require configuring the right transport for both synchronous calls and streaming. Retries must fit within the overall budget, and application-level cancellation should be tested with the actual HTTP client. Layering timeouts properly, observing latency, and testing network scenarios keep applications from hanging indefinitely while letting legitimate AI tasks complete.
