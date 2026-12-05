# Observability for ChatClient call and stream

## 1. Why observe both call and stream?

A Spring AI application has two common ways to respond. With `call()`, the application waits for the answer and returns the full content. With `stream()`, the application forwards content chunks to the user as they arrive. Even with the same model, prompt, and advisors, the operational experience can be very different:

- `call()` takes 2 seconds before the complete answer is available.
- `stream()` delivers the first chunk after 300 ms and finishes after 3 seconds.
- A streaming client cancels the connection after 500 ms; the user sees a few content chunks, but the full turn has not completed.
- A RAG advisor querying the vector store is slow, delaying both `call()` and `stream()` before the model even starts.
- A tool is invoked multiple times, increasing tokens, cost, and latency, yet looking only at the ChatClient timer does not reveal the root cause.

**Observability** helps answer three questions: *what is happening during a call, at which step, and how much time/resources does it consume?* It does not by itself conclude whether an answer is correct.

This lesson belongs to the **ChatClient and Advisors** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. Within this module, observability should be combined with datasets and relevance, fact checking, and RAG/tool flow evaluations to detect quality and cost regressions across versions of prompts, models, advisors, and pipelines.

After this lesson, you will be able to:

1. Distinguish observations across the `ChatClient`, advisor, model, vector store, and tool layers.
2. Correctly interpret the observation characteristics of `call()` and `stream()`, including subscription timing and stream cancellation.
3. Configure Spring Boot/Micrometer to collect metrics and traces; avoid creating `ChatClient` in ways that lose observability configuration.
4. Read low/high-cardinality tags and avoid unintentionally logging prompts or sensitive data.
5. Add metrics for time to first chunk, total stream duration, and complete/error/cancel statuses.
6. Correlate traces with evaluation data to analyze quality, token usage, cost, and latency.

> Examples and observation names use Spring AI **2.1.0** documentation as the baseline. APIs, properties, exported metric names, or trace context propagation may vary across versions of Spring AI, Spring Boot, Micrometer, and providers. Always verify against your dependencies and the corresponding documentation.

## 2. What is an Observation in Spring AI?

Spring AI builds on the **Micrometer Observation** mechanism of the Spring ecosystem to represent a tracked operation. Depending on configuration, a single observation can produce:

- **Metric**: statistical values that can be aggregated over time, such as call count, average duration, or token count.
- **Trace/span**: a record of a processing turn showing parent–child relationships between components.
- **Trace-correlated logs**: events and errors carrying a trace ID/span ID to look up the exact execution turn when logging/tracing is configured.

**Observation is not synonymous with a logger.** `SimpleLoggerAdvisor` can log requests/responses for debugging, but it does not replace multi-layer observability. Conversely, metrics and traces can operate without outputting verbatim questions and answers.

Typical structure of a RAG turn:

```mermaid
flowchart TD
    API["HTTP endpoint / job"] --> CLIENT["ChatClient observation"]
    CLIENT --> A1["Advisor: memory"]
    A1 --> A2["Advisor: RAG"]
    A2 --> VECTOR["VectorStore observation"]
    A2 --> MODEL["ChatModel observation"]
    MODEL --> TOOL["Tool observation if any"]
    MODEL --> PROVIDER["Provider / HTTP request"]
    CLIENT --> RESULT["Content / streamed chunks"]
    RESULT --> REPORT["Metrics, traces, and logs"]

    CLIENT -. "runId / traceId" .-> EVAL["Evaluation dataset + verdict"]
```

This diagram illustrates **logical relationships** and does not guarantee every exporter will always render the exact same spans. In streaming, reactive or SDK processing may cross threads; verify context propagation with real traces.

## 3. Observation layers to distinguish

According to the Spring AI 2.1.0 Observability documentation:

| Layer | Observation name | What does it measure? | What does it NOT prove by itself? |
|---|---|---|---|
| `ChatClient` | `spring.ai.chat.client` | `ChatClient` `call()/stream()` operation and trace context propagation | That all cost belongs to a single model call |
| Advisor | `spring.ai.advisor` | Advisor execution time, **including the time of inner advisors** | Which advisor is slow if you just sum all timers |
| ChatModel | `gen_ai.client.operation` | Model/provider invocation | That the entire RAG pipeline had only one model turn |
| Token usage | `gen_ai.client.token.usage` | Tokens reported by the provider for model calls | Actual monetary cost without a pricing table or usage data |
| Tool calling | `spring.ai.tool` | Duration/errors and metadata of the invoked tool | That the right tool was chosen for the business requirement |
| VectorStore | `db.vector.client.operation` | Vector store queries/operations | That the retrieved context was accurate or sufficient |

**Important note on latency:** a `ChatClient` timer can wrap advisors and the model, an advisor timer can wrap inner advisors, and the model timer sits inside that execution path. **Do not sum the durations across layers** to calculate end-to-end latency, because you will double-count nested intervals.

A single `ChatClient` turn can also trigger multiple `ChatModel` calls (query rewrite, tool loop, fallback) or zero model calls if an advisor short-circuits early; therefore, the number of `ChatClient` operations does not necessarily equal the number of model operations.

### 3.1. Metrics and traces differ in cardinality

In Spring AI documentation, **low-cardinality keys** are added to both metrics and traces; **high-cardinality keys** should only appear in traces.

- Low cardinality: a finite set of values suitable for aggregation, such as operation type or streaming flag.
- High cardinality: potentially many distinct values, such as conversation IDs or advisor/tool names; must be managed carefully because they easily increase storage costs and expose data.
- User data such as full prompts, full completions, tool arguments, and internal documents also carry sensitivity risks and should not be placed in metric labels.

These conventions are an important part of designing dashboards across multiple projects and environments.

## 4. ChatClient call lifecycle: when does observation start?

Synchronous call:

```java
String answer = chatClient.prompt()
    .user("Summarize the refund policy in 2 sentences.")
    .call()
    .content();
```

According to the ChatClient documentation, `call()` selects **synchronous processing**, but calling `call()` itself does not always trigger the model request immediately. Execution happens when the result is retrieved via a terminal method such as `content()`, `chatResponse()`, or `responseEntity(...)`.

Therefore, this measurement is wrong:

```java
long started = System.nanoTime();
var spec = chatClient.prompt()
    .user("State the refund policy")
    .call();
long elapsed = System.nanoTime() - started;
// elapsed only measures building the spec, not the full model call.
```

Measuring around the terminal method reflects the actual processing turn:

```java
long started = System.nanoTime();

String answer = chatClient.prompt()
    .user("State the refund policy")
    .call()
    .content();

long elapsedNanos = System.nanoTime() - started;
```

Caller-side `System.nanoTime()` measurements are useful for quick checks, but they **do not replace** official tracing/metrics. They may include surrounding work outside the call, whereas model/advisor spans provide deeper visibility.

### 4.1. Retrieving ChatResponse when metadata is needed

```java
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = chatClient.prompt()
    .user("What is the refund deadline?")
    .call()
    .chatResponse();

if (response != null && response.getResult() != null) {
    String content = response.getResult().getOutput().getText();
    // response also carries metadata depending on provider/version.
}
```

`ChatResponse` can contain model metadata and usage. Do not confuse model metadata with trace IDs or quality evaluation results; each type of information needs its own storage.

## 5. ChatClient stream lifecycle: subscription, chunks, and termination

Streaming call:

```java
import reactor.core.publisher.Flux;

Flux<String> output = chatClient.prompt()
    .user("Briefly explain the refund policy.")
    .stream()
    .content();
```

`stream().content()` returns `Flux<String>`. In standard reactive usage, **creating a Flux does not mean the full response has been received**; processing occurs when there is a subscriber, such as the web framework subscribing to send data or code calling `subscribe()`.

Example usage in a service:

```java
import reactor.core.publisher.Flux;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ChatAnswerService {

    private final ChatClient chatClient;

    public ChatAnswerService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answerOnce(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }

    public Flux<String> answerStream(String question) {
        return chatClient.prompt()
            .user(question)
            .stream()
            .content();
    }
}
```

In a reactive web endpoint, you should **return the `Flux` to the framework** so the framework manages subscription and data delivery, rather than calling `subscribe()` yourself and losing control over error handling and cancellation. You should also avoid calling `block()` on an event-loop thread, as it can block the processing thread.

### 5.1. A stream has multiple timestamps

A streaming run can involve:

1. **Request accepted**: the application receives the user request.
2. **Subscription**: the stream begins being consumed.
3. **First chunk**: the first content chunk is delivered to the subscriber.
4. **Completion**: the stream finishes normally.
5. **Error**: the stream terminates due to an error.
6. **Cancel**: the subscriber cancels before completion (user closes the browser, upstream timeout, `take(n)`, etc.).

From these, we derive the following indicators:

| Indicator | Interpretation |
|---|---|
| Time to first chunk | From subscription to the first content chunk received by the application |
| Total stream duration | From subscription to complete/error/cancel |
| Stream cancellation rate | Percentage of streams cancelled; needs breakdown by scenario |
| Stream error rate | Runtime error rate during streaming |
| Chunk count / bytes | Number of chunks or bytes transferred, **not token count** |
| Token usage | Token count reported by the model/provider when available |

**Do not mechanically equate "first chunk" with "first token".** A chunk may contain multiple tokens, a partial token, or buffered/transformed data. If reporting TTFT (time-to-first-token), verify the measurement accuracy per provider. In application code, naming it *time to first chunk* more accurately reflects what is actually measured.

### 5.2. Streaming should not create one observation per character

The `spring.ai.chat.client` observation tracks the **stream operation** at the call level, not a separate observation for each emitted character. If you create metric labels containing individual chunks or answers, you will explode cardinality and leak content.

When the observation completes and how cancellation is handled depend on the version and reactive implementation. When defining SLA requirements, measure and test the complete, error, and cancel branches on the exact Spring AI version you use.

## 6. Tags of spring.ai.chat.client

The Spring AI 2.1.0 documentation lists the **low-cardinality keys**:

| Key | Value or meaning |
|---|---|
| `gen_ai.operation.name` | `framework` |
| `gen_ai.system` | `spring_ai` |
| `spring.ai.chat.client.stream` | `true` or `false` |
| `spring.ai.kind` | `chat_client` |

And the **high-cardinality keys** in traces:

| Key | Meaning |
|---|---|
| `spring.ai.chat.client.advisors` | Advisors configured on the ChatClient |
| `spring.ai.chat.client.conversation.id` | Conversation identifier when using memory |
| `spring.ai.chat.client.tool.names` | Tool names passed to the ChatClient |

The `spring.ai.chat.client.stream` flag is an easy signal for comparing **call vs. stream**. However, to compare the two modes fairly, ensure that the question distribution, output length, model, and pipeline are roughly equivalent.

**Do not put `conversation.id` or prompt text into application-defined low-cardinality tags.** Doing so can generate millions of metric series and expose personal data.

### 6.1. Metric names may differ before and after export

Observation names typically use dots such as `spring.ai.chat.client`. A backend like Prometheus may convert metric names, units, and labels to underscore format according to registry/exporter conventions. Therefore, when building dashboards:

1. Check the actual metric list in Actuator or your backend.
2. Confirm the exported name and unit.
3. Verify the `spring.ai.chat.client.stream` label after backend normalization.
4. Only compare metrics with identical semantics across versions.

Do not assume span names, timer names, and Prometheus series names will always look identical.

## 7. Observing individual advisors

Spring AI records `spring.ai.advisor` when an advisor executes. Key published attributes:

| Group | Key | Meaning |
|---|---|---|
| Low-cardinality | `gen_ai.operation.name` | `framework` |
| Low-cardinality | `gen_ai.system` | `spring_ai` |
| Low-cardinality | `spring.ai.advisor.name` | Advisor name |
| Low-cardinality | `spring.ai.kind` | `advisor` |
| High-cardinality | `spring.ai.advisor.order` | Position/order in the advisor chain |

Advisors in Spring AI are ordered by `getOrder()`; **smaller values run earlier on the request path and later on the response path**. Each advisor can modify the prompt, read memory, perform retrieval, short-circuit subsequent calls, or adjust the response.

An advisor observation measures processing time **including inner advisors**. Visualize it as:

```text
ChatClient
  └─ MemoryAdvisor        1200 ms
      └─ RAGAdvisor       1100 ms
          ├─ VectorStore   100 ms
          └─ ChatModel     900 ms
```

Adding `1200 + 1100 + 100 + 900` produces a number larger than the actual elapsed time due to **double-counting nested spans**. In a trace viewer, inspect self-time/exclusive-time (if available) or examine child span durations to see what each advisor does.

### 7.1. Advisors for observation vs. advisors that alter content

- `SimpleLoggerAdvisor` is used to inspect requests/responses in logs; consider PII and log volume.
- A RAG advisor issues retrieval queries/documents and can increase the latency of a ChatClient turn.
- A memory advisor may fetch additional conversation history, lengthening the prompt and increasing input tokens.
- A tool calling advisor can trigger multiple ChatModel turns and tool executions within a single operation.

Do not treat the presence of a `spring.ai.advisor` timer as proof that RAG retrieval is accurate or hallucination-free. Content verification requires datasets, provenance, and criterion-based evaluators.

## 8. Enabling metrics and traces with Spring Boot

A Spring Boot application using Spring AI typically receives `ChatClient.Builder` via auto-configuration. To collect observability data, you need an **ObservationRegistry** and appropriate observation handlers/exporters. Common setup:

1. Spring Boot Actuator to expose metrics/health endpoints and Micrometer infrastructure.
2. An appropriate Micrometer `MeterRegistry` to store/export metrics to a backend.
3. A Micrometer Tracing bridge, exporter, and collector if distributed tracing is desired.
4. The provider/model starter and Spring AI components used by the application.

The Maven dependency example below illustrates the two main groups, not a complete `pom.xml`:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
```

If using Maven/BOM with Spring Boot 4.x, verify starter/bridge names and version compatibility from the appropriate Boot guide. These two dependencies are enough to illustrate the **metrics** setup, but they **do not automatically export distributed traces**: you still need a tracing bridge, exporter, and backend configuration.

### 8.1. Configuration for a controlled development environment

Example `application.yml` ready to use with matching dependencies and versions:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  tracing:
    sampling:
      probability: 1.0

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
```

In YAML, make sure to nest both property groups `spring.ai.chat.client.observations` and `spring.ai.chat.observations` under the same `chat` key; do not create two duplicate `chat` keys in the same map. Sampling `1.0` should only be used in small test environments, because recording every trace in production can be costly to store; production sampling rates must balance diagnostic needs against resources.

For `/actuator/prometheus`, a Prometheus registry and proper exposure configuration are required. Do not publicly expose observation endpoints containing internal details; use an administrative network, authentication, and authorization.

### 8.2. Creating ChatClient properly to preserve observations

In Spring Boot, prefer the **auto-configured builder**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ChatClientConfig {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

Spring AI documentation warns that calling `ChatClient.create(chatModel)` or `ChatClient.builder(chatModel)` directly instead of using the auto-configured builder may **bypass observability and `ChatClientBuilderCustomizer` beans** configured by Spring Boot.

In multi-model applications, use `ChatClientBuilderConfigurer` or build the builder with `ObservationRegistry` and the corresponding conventions/customizers. Example following the 2.1 branch API structure:

```java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.model.chat.client.autoconfigure.ChatClientBuilderConfigurer;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MultiModelChatClientConfig {

    @Bean
    ChatClient judgeChatClient(
            @Qualifier("judgeChatModel") ChatModel judgeModel,
            ObservationRegistry registry,
            ChatClientBuilderConfigurer configurer) {

        ChatClient.Builder builder = ChatClient.builder(
            judgeModel, registry, null, null, null
        );

        return configurer.configure(builder).build();
    }
}
```

Here, `judgeChatModel` must be an application-defined bean; verify the factory API and auto-configurer package against your actual dependencies. Using `ChatClientBuilderConfigurer` preserves important customizers instead of creating an isolated, unobserved client.

## 9. Example observable ChatClient call in a service

Assume Spring Boot has configured `ChatClient` and `MeterRegistry`. A service calling the model:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class PolicyAnswerService {

    private final ChatClient client;

    public PolicyAnswerService(ChatClient client) {
        this.client = client;
    }

    public String answer(String question) {
        return client.prompt()
            .system("Answer only from the provided policy.")
            .user(question)
            .call()
            .content();
    }
}
```

When execution succeeds and observability infrastructure is enabled, you can inspect:

- Timer/trace of `spring.ai.chat.client` with `spring.ai.chat.client.stream=false`.
- Advisor observations if the client has advisors.
- Model operation and token usage if the model/provider is instrumented.
- Trace ID/span ID linking an answer to its associated retrieval and tool calls.

A call can fail due to provider, configuration, or advisor issues. Observability reveals the **operational failure mode**; to verify whether the answer complies with the policy, content evaluation is still required.

## 10. Example ChatClient stream and supplemental measurements

Spring AI provides client- and model-layer observations. However, if a dashboard needs to know **how soon the user sees the first chunk**, add supplemental application-side measurements. Example using Reactor and Micrometer:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

@Service
public class MeasuredStreamingService {

    private final ChatClient client;
    private final MeterRegistry meters;

    public MeasuredStreamingService(
            ChatClient client,
            MeterRegistry meters) {
        this.client = client;
        this.meters = meters;
    }

    public Flux<String> stream(String question) {
        // defer: start a fresh timer for EACH subscription.
        return Flux.defer(() -> {
            long started = System.nanoTime();
            AtomicBoolean firstSeen = new AtomicBoolean(false);

            return client.prompt()
                .user(question)
                .stream()
                .content()
                .doOnNext(chunk -> {
                    if (firstSeen.compareAndSet(false, true)) {
                        Timer.builder("app.ai.stream.first.chunk")
                            .description("Time to first observed chunk")
                            .register(meters)
                            .record(
                                System.nanoTime() - started,
                                TimeUnit.NANOSECONDS
                            );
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
                        .description("Duration until stream termination")
                        .tag("outcome", outcome)
                        .register(meters)
                        .record(
                            System.nanoTime() - started,
                            TimeUnit.NANOSECONDS
                        );
                });
        });
    }
}
```

How this measurement works:

- `Flux.defer(...)` creates separate `started` and `firstSeen` state per subscription; state is never shared across users.
- `doOnNext` measures the **first chunk arrival**, without counting tokens or logging chunk contents.
- `doFinally` runs for complete/error/cancel branches; the `outcome` tag has a finite set of values.
- If the subscriber cancels before the first chunk, the `first.chunk` timer may not record an entry for that run. Report total stream count alongside the first-chunk coverage rate.
- Subscribing to the same `Flux` multiple times can trigger **multiple model calls**, so the application must control subscriptions.
- These are **custom metrics** prefixed with `app.ai.*`, not default Spring AI metric names.
- Application-side timers include scheduling, buffering, and reactive overhead, so they must not be interpreted as internal model processing time.

### 10.1. Returning the stream from a controller

A simple Spring WebFlux pattern:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
class ChatStreamController {

    private final MeasuredStreamingService service;

    ChatStreamController(MeasuredStreamingService service) {
        this.service = service;
    }

    @GetMapping(
        value = "/api/answers/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    Flux<String> stream(@RequestParam String question) {
        return service.stream(question);
    }
}
```

The framework subscribes and forwards content chunks to the client according to transport settings. In practice, check SSE event framing, proxy buffering, timeouts, and client disconnect signals. The plain string return in this example is illustrative; for sensitive data or authentication requirements, apply appropriate endpoint security controls.

### 10.2. Why not measure with collectList() and claim streaming is fast?

If you write:

```java
String fullAnswer = chatClient.prompt()
    .user("Explain the policy")
    .stream()
    .content()
    .collectList()
    .map(parts -> String.join("", parts))
    .block();
```

then the caller still waits until the **entire stream completes** to receive the full answer. This is a pattern for aggregating a stream in tests or synchronous apps; it removes the UI benefit of progressive delivery. Never report the completion time of this snippet as time to first chunk.

In reactive environments, avoid `block()` on event-loop threads and ensure appropriate timeouts if bridging into a synchronous flow.

## 11. Analyzing traces when call and stream cross threads

Streaming often runs across Reactor, schedulers, or async SDKs. Common issues when switching threads:

- Trace context is preserved in the `ChatClient` layer but lost when a library callback executes outside the Reactor context.
- Model/HTTP spans no longer appear under the same parent–child branch in the trace viewer.
- Client disconnect errors are not tagged as `cancel`.
- An advisor only implements `adviseCall()` and lacks the corresponding streaming handler in that advisor API version.
- Code calling `subscribe()` manually inside a service breaks the link to the HTTP request or leaves errors unhandled.

**Best practice:** prefer Spring Boot autoconfiguration, tracing bridges, and supported reactive integrations for your current version. Do not manually copy `ThreadLocal` trace IDs across `publishOn()` or `subscribeOn()` without proper context propagation. When introducing custom schedulers, test with real traces.

### 11.1. Provider-specific limitations in Spring AI 2.1.0

The Spring AI 2.1.0 Observability documentation notes that OpenAI and Anthropic models emit HTTP-layer observations; however, for **OpenAI streaming**, the HTTP span may be recorded **outside the chat-model span** because the SDK's async flow crosses a thread pool that does not preserve observation context at that point. For non-streaming and Anthropic streaming, the documentation describes fuller span nesting, while also noting a separate exception when using a self-configured Anthropic async client.

This means **a missing parent–child span relationship does not prove no HTTP request occurred**, and you should not generalize one provider's behavior to all providers. When upgrading SDKs or Spring AI, re-check current limitations and verify with concrete traces.

### 11.2. Custom advisors must handle both call and stream

Spring AI 2.1.x uses interfaces related to `CallAdvisor` / `CallAdvisorChain` and `StreamAdvisor` / `StreamAdvisorChain`. When writing a custom advisor to process requests or log observations:

1. Decide whether the advisor supports synchronous calls, streaming, or both.
2. In `adviseCall(...)`, invoke the next chain exactly once as designed.
3. In `adviseStream(...)`, manage the publisher/reactive lifecycle properly without arbitrary blocking calls.
4. Preserve tracing context across the reactive pipeline via the framework.
5. Distinguish errors and cancellations from normal completion.
6. Do not log raw prompts/responses by default.

Many built-in advisors are already instrumented; avoid adding redundant timers at the same layer unless capturing a clear additional business metric.

## 12. Logging prompts, completions, and sensitive data

The Spring AI 2.1.0 documentation lists two properties for **ChatClient**:

| Property | Default | Meaning |
|---|---|---|
| `spring.ai.chat.client.observations.log-prompt` | `false` | Whether to log prompt content via the observation mechanism |
| `spring.ai.chat.client.observations.log-completion` | `false` | Whether to log completion content |

And separate properties for **ChatModel**:

| Property | Default |
|---|---|
| `spring.ai.chat.observations.log-prompt` | `false` |
| `spring.ai.chat.observations.log-completion` | `false` |
| `spring.ai.chat.observations.include-error-logging` | `false` |

Enabling content logging can expose PII, secrets, system prompts, RAG documents, or sensitive answers. Enable it only in access-controlled environments with proper data retention and redaction policies.

### 12.1. SimpleLoggerAdvisor is not free from security concerns

`SimpleLoggerAdvisor` is helpful for debugging, but it can log request/response content. If you enable debug logging for the advisor package, know where logs go, who can read them, how long they are retained, and whether redaction is applied.

Preferred operational guidelines:

- Use counters/timers and finite trace tags for broad observability.
- Extract full content only when genuinely needed for investigation and permitted by policy.
- Redact personal data, secret keys, sensitive queries, and tool outputs.
- Do not place full prompts or completions in metric labels.
- Whenever possible, store access-controlled source reference IDs/versions instead of copying verbatim text.

### 12.2. Do not turn every conversation ID into a metric label

`spring.ai.chat.client.conversation.id` can appear in traces under high-cardinality conventions. However, attaching this value to a custom counter will generate excessive metric series. To isolate individual cases, store correlation IDs in logs/traces or in an appropriately access-controlled results table.

## 13. Reading metrics and identifying bottlenecks

A practical dashboard should cover these groups:

| Group | Metrics | Meaning |
|---|---|---|
| ChatClient | `call`/`stream` count, duration, error rate | Overview of application interactions |
| Advisor | Duration by advisor name | Memory, RAG, cache, or tool orchestration |
| Model | Model turn count, duration, token usage | Provider latency and resource consumption |
| Retrieval | Vector store query duration, document count | Detect slow retrieval or missing evidence |
| Tool | Tool duration, error rate | Diagnose tool failures or bottlenecks |
| Stream UX | Time to first chunk, total duration, cancel rate | User experience during progressive delivery |
| Quality | Relevance/factuality pass rate, judge errors | Detect content defects, not just runtime errors |

Values such as number of retrieved documents, time to first chunk, and quality verdict are **application-defined custom metrics** if Spring AI does not emit them out of the box.

### 13.1. Distinguishing mean latency from P95

- **Mean** shows the overall trend but can hide very slow outliers.
- **P95/P99** captures tail latency; requires properly configured histograms/quantiles.
- **Time to first chunk** is critical for streaming UX, though it does not replace total completion time.
- A high **cancel rate** may stem from user drop-off, proxy timeouts, poor network, or unhelpful responses; additional context is needed to determine the cause.

Hypothetical numbers example:

| Mode | First chunk | Total duration | Output tokens |
|---|---:|---:|---:|
| Call | N/A | 2.4 s | 180 |
| Stream | 0.3 s | 3.1 s | 180 |

You cannot claim stream is "faster overall": it **renders earlier** but finishes later in this example. Choosing between call and stream requires evaluating UX, operational cost, error/cancellation behavior, and task nature.

### 13.2. Token usage is not cost

The `gen_ai.client.token.usage` metric depends on tokens reported by the provider. In a Prometheus backend, Spring AI 2.1.0 documentation describes the `gen_ai_client_token_usage_total` metric and the `gen_ai_token_type` label with values `input`, `output`, or `total`.

**Do not add `input + output + total`** to get the sum, because `total` already includes the other two. When a provider does not report usage, the counter may not increment, which does not mean the model performed no work.

Cost must be calculated separately from:

```text
estimatedCost =
    inputTokens × pricePerInputToken
    + outputTokens × pricePerOutputToken
    + (other tool/embedding/rerank fees if applicable)
```

Pricing also depends on model, provider, effective date, and billing unit. Never use `getScore()` from `EvaluationResponse` as cost. In cancelled or failed streams, usage may be missing or only an estimate, so record the completeness status of usage.

## 14. Observing ChatClient in RAG

Suppose a request asks about the refund policy:

```text
User
  → ChatClient
  → Retrieval advisor
  → VectorStore search
  → Context assembly
  → ChatModel
  → Output / Stream
```

Observability helps answer:

1. **Is retrieval slow?** Check the vector store span and the corresponding advisor processing time.
2. **Is the prompt growing longer?** Check model token usage (without needing to log the full prompt).
3. **Is the model taking long to generate?** Check model duration; streaming may display the first chunk faster than total duration.
4. **Are tools multiplying call rounds?** Inspect tool spans and the number of model operations.
5. **Is the judge taking a long time?** Separate judge/evaluation traces from generation traces to avoid misattributing latency.

However, a RAG pipeline with fast retrieval **does not guarantee** the right documents were fetched. Compare against gold document IDs, verify source versions, and evaluate answer groundedness.

### 14.1. Linking observability with EvaluationRequest

When working with a dataset containing questions, context, and answers, store:

| Field | Source |
|---|---|
| `caseId` | Evaluation dataset |
| `runId` / trace ID | Orchestration/tracing |
| `userText` | Original question |
| `dataList` | Context actually supplied to the model |
| `responseContent` | Answer being evaluated |
| `promptVersion`, `modelVersion`, `retrieverVersion` | Run metadata |
| `judgeModel`, `rubricVersion` | Evaluator configuration |
| `isPass()`, `feedback` | EvaluationResponse |
| Latency, tokens, cost | Metrics/provider telemetry |

`EvaluationRequest` does not carry a trace ID by itself, and `EvaluationResponse` does not measure latency or cost. To investigate a case failing relevance or fact checking, you need a **correlation identifier** linking quality reports to spans/metrics.

### 14.2. Measuring quality for call vs. stream

The two modes can differ in how answers are collected:

- For call: the full `responseContent` is usually available right after the terminal method.
- For stream: chunks must be aggregated **after normal stream completion** if evaluating the complete text.
- If a stream is cancelled mid-way, do not treat the incomplete text as a finished answer and evaluate it as a full output without labeling it.
- If a stream errors after emitting some chunks, record the **partial/error** status and handle it under a dedicated rubric/dataset slice.

A fair quality comparison requires keeping the question, source documents, prompt, and model configuration consistent where possible; never mix partial outputs with full completions.

## 15. Combined quality and operational report template

Example application-designed record:

```json
{
  "caseId": "refund-policy-001",
  "runId": "run-2026-11-27-001",
  "traceId": "trace-example-001",
  "mode": "stream",
  "streamStatus": "complete",
  "chatClientDurationMs": 3150,
  "timeToFirstChunkMs": 340,
  "modelDurationMs": 2810,
  "retrievalDurationMs": 140,
  "inputTokens": 780,
  "outputTokens": 190,
  "usageSource": "provider",
  "promptVersion": "p12",
  "modelVersion": "provider-model-v2",
  "retrieverVersion": "index-v5",
  "quality": {
    "criterion": "factual-support",
    "evaluatorVersion": "judge-rubric-v3",
    "status": "EVALUATED_PASS",
    "pass": true
  }
}
```

This is an **illustrative schema**, not automatic Spring AI output or real production data. The numbers are examples; production adoption requires a collection pipeline, consistent time units, usage completeness verification, and trace ID protection.

If a single run makes multiple model calls due to tools or fallbacks, `modelDurationMs` must be clearly defined as total, critical path, or per-turn; **do not sum all nested spans by default**.

## 16. Testing observability for call and stream

With JUnit/Spring Boot, you can write integration tests using a test model provider, local model, or suitable mock model. Different objectives should be tested separately:

| Test type | What to verify |
|---|---|
| Service/reactive metrics unit test | Custom first chunk and total duration timers record accurately |
| ChatClient call integration test | Observation has `stream=false` tag and completes |
| ChatClient stream integration test | Subscriber attached, chunks received, observation/cancellation recorded |
| Advisor test | Chain order, advisor trace span, data not unexpectedly altered |
| Provider test | Token usage, errors, HTTP spans match provider capabilities |
| Dataset evaluation | Final output passes relevance/factuality, not confused with instrumentation |

### 16.1. Manual testing scenario in development

1. Enable Spring Boot Actuator and a metrics registry.
2. Call the `call()` endpoint once; check `spring.ai.chat.client` has streaming flag `false`.
3. Call the streaming endpoint and **wait for stream completion**; verify flag `true`, custom first chunk timer, and total timer.
4. Cancel the client mid-stream; check timer `outcome=cancel` and signal handling on the HTTP server.
5. Simulate a provider error; inspect span/error and distinguish it from `EvaluationResponse.isPass()==false`.
6. Add a RAG advisor; compare ChatClient, advisor, VectorStore, and ChatModel durations without summing nested timers.
7. Verify whether traces link HTTP/model/provider spans according to SDK capabilities and configuration.
8. Inspect logs to confirm no sensitive content is emitted unintentionally.

**Do not use stream cancellation tests to validate final content:** cancelled runs do not produce reliable full completions. Track cancelled stream counts separately.

### 16.2. Writing assertions for timers

Metric names, tags, and handlers depend on the version. An integration test verifying `spring.ai.chat.client` with `MeterRegistry` must have both a registry and an `ObservationHandler` recording metrics, and must **complete the operation** before reading the timer. Creating a `Flux` without subscribing, or reading meters while a stream is still running, can cause assertions to fail.

Additionally, timers do not prove the model generated accurate content. For quality checks, run evaluators on completed outputs against an independent dataset.

## 17. Common mistakes

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Assuming `.call()` alone invokes the model | Terminal methods actually trigger result retrieval | Measure around `content()/chatResponse()` |
| Creating a `Flux` and reading metrics before subscription | Stream execution may not have started | Subscribe or return `Flux` to the framework and await completion |
| Treating first chunk as exact first token | A chunk is not synonymous with a token | Name the metric accurately and document how it is measured |
| Not distinguishing complete/error/cancel | Total duration may mix in partial streams | Use `doFinally` or equivalent signal handling |
| Creating `ChatClient` manually bypassing auto-config | May drop observations and customizers | Prefer the auto-configured builder or configurer |
| Summing ChatClient + Advisor + Model timers | Double-counts nested spans | Inspect waterfall/self-time in traces |
| Treating ChatClient count as model call count | Tool loops, RAG, and fallbacks add calls | Measure model operations separately |
| Using `getScore()` as latency/token telemetry | Score belongs to evaluation rubrics | Collect telemetry from model/usage/timers |
| Assuming streaming always has parent–child HTTP spans | SDK/provider has context propagation limits | Verify per provider and version |
| Enabling prompt/completion logging globally | Leaks PII, secrets, and RAG context | Keep off by default; enforce redaction and access control |
| Putting every conversation ID into a metric label | Very high cardinality | Attach only to traces or appropriate reports |
| Comparing call pass rate against partial streams | Evaluation inputs are not comparable | Evaluate only complete outputs or group separately |
| Running judge alongside serving without separating metrics | Costs and latency get misattributed | Separate generation and evaluation spans |
| Reading `total` token metric and adding `input + output` | Double-counts tokens | Choose one consistent aggregation approach |

## 18. Practice exercises

### Exercise 1 — Choosing the right observation

An application calls `ChatClient.stream()`, and users receive the first chunk very late. You see the `ChatClient` timer is slow. Which other observations should you inspect?

**Hint:** check advisor spans, VectorStore queries, ChatModel duration, tool calls, and custom time-to-first-chunk. Do not assume the model is the culprit when RAG may consume most of the time before model generation starts.

### Exercise 2 — Why is the timer missing?

A developer writes:

```java
Flux<String> result = chatClient.prompt()
    .user("Hello")
    .stream()
    .content();

// Flux not returned, not subscribed, yet metrics are queried immediately.
```

**Answer:** The reactive stream has not been consumed yet; you cannot assume the model operation and observation have finished. Subscribe or let the framework manage the subscriber, await the terminal signal, and then inspect metrics.

### Exercise 3 — Diagnosing a cancelled stream

A stream had a 200 ms first chunk, then the client closed the connection after 900 ms. Should the incomplete answer be fed into factuality evaluation as a full answer?

**Answer:** Not by default. Tag it as partial/cancelled and store operational details separately. If you want to evaluate behavior on truncated outputs, use a dedicated rubric.

### Exercise 4 — Checking advisor timing

Advisor A reports 1.4 seconds, Advisor B inside A reports 1.2 seconds, and the model inside B reports 1.0 seconds. Is the total latency of the turn 3.6 seconds?

**Answer:** No. Those timers are nested; summing them double-counts elapsed time. Inspect the waterfall and self-time to isolate each step.

### Exercise 5 — Observability and quality

Prompt v2 increases the relevance pass rate, but also increases token usage and P95 latency. Can you conclude v2 is better?

**Answer:** You must use the same dataset and judge/rubric, verify factuality, result reliability, tail latency, and cost. This is a product trade-off decision based on quality and cost thresholds, not a single metric.

### Exercise 6 — Trace missing parent–child relationship

On Spring AI 2.1.0 with an OpenAI streaming setup, an HTTP span appears without being nested under the model span. Does this mean no HTTP request ran?

**Answer:** No. The documentation notes context propagation limitations in the async streaming path. Check the provider/version docs, tracing bridge, trace ID, and actual network traffic before drawing conclusions.

## 19. Production implementation checklist

- [ ] Identified the exact Spring AI, Boot, Micrometer, and provider versions in use?
- [ ] Obtained `ChatClient` from the auto-configured builder or configured `ObservationRegistry` properly?
- [ ] Set up the required `MeterRegistry`/tracing bridge/exporter?
- [ ] Observed both `spring.ai.chat.client.stream=true/false`?
- [ ] Measured first chunk/total duration separately, classifying complete/error/cancel?
- [ ] Prevented unintended multiple subscriptions to the same publisher?
- [ ] Distinguished ChatClient, Advisor, ChatModel, VectorStore, and Tool observations?
- [ ] Avoided summing metrics from nested spans?
- [ ] Verified trace context propagation across Reactor/provider async boundaries for your version?
- [ ] Kept prompt/completion logging disabled unless explicitly approved?
- [ ] Excluded prompts, conversation IDs, and trace IDs from custom metric labels?
- [ ] Linked run ID/trace ID with relevance/fact checking reports?
- [ ] Separated latency/usage across generation, retrieval/tool, and judge?
- [ ] Included coverage/error rate alongside quality pass rate on dashboards?
- [ ] Secured Actuator/Prometheus endpoints and trace/log retention?

## 20. Summary and references

Both `ChatClient.call()` and `ChatClient.stream()` are observed by Spring AI, yet they exhibit different timing characteristics. **Call** measures time until the complete result; **stream** can display output earlier while introducing subscription, chunk, completion, error, and cancellation states. Distinguishing the ChatClient, advisor, model, vector store, and tool layers helps diagnose performance without mis-summing nested intervals. Linking observability with evaluation datasets reveals whether quality shifts stem from retrieval, generation, the judge, or orchestration.

Official references:

1. [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/): `spring.ai.chat.client` and `spring.ai.advisor` names, low/high cardinality tags, content logging config, and model/tool/vector observations.
2. [Spring AI 2.1.0 — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `call()` and `stream()` semantics, terminal methods, response types, and auto-configured builder notes.
3. [Spring AI 2.1.0 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): advisor chain, ordering, `CallAdvisor`, `StreamAdvisor`, and observability support.
4. [Spring AI 2.1 — ChatClientBuilderConfigurer Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/chat/client/autoconfigure/ChatClientBuilderConfigurer.html): configuring builders in multi-model setups.
5. [Spring AI 2.1 — ChatClient Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClient.html): factories and builder methods.
6. [Spring AI — OpenAI Chat Observability](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): HTTP/model layers and streaming nesting limitations.
7. [Spring AI — Anthropic Chat Observability](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html): HTTP spans and notes when using a custom async client.
8. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) and [Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer/Actuator infrastructure, exporters, and sampling configuration.
9. [Spring AI 2.1 — Metrics Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): token usage and Prometheus examples; **cross-check** against your release since the URL references a snapshot.

*Examples are illustrative and do not constitute a complete Spring Boot project. Before deploying, verify dependencies and exporter/tracing infrastructure, keep sensitive data logging disabled unless intended, and run real tests covering call, stream, error, and cancel on your project's Spring AI and provider versions.*
