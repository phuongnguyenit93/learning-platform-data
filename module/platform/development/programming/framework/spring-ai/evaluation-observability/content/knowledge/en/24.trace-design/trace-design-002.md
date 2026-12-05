# Propagating Trace Context Across Services

A Spring AI system does not necessarily live inside a single JVM. An HTTP request may pass through an API gateway, an application using `ChatClient`, a RAG retrieval advisor, a vector search service, a model provider, a business tool, and an evaluation worker afterward. Each component can record its own spans, yet if **trace context is not propagated properly**, those spans appear as multiple unrelated traces. Even with abundant telemetry, tracing the root cause of timeouts, HTTP 429s, wrong tool arguments, or drops in relevance/factuality remains difficult.

This lesson belongs to the **Trace Design** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module. We will design how to propagate trace context across **HTTP, thread pools, Reactor, message queues, and async evaluation jobs** using Micrometer Observation/Tracing, OpenTelemetry, and the W3C standard. The ultimate goal is tying **metrics, traces, latency, tokens, cost, and rubric verdicts** to the exact request, test case, prompt, model, and RAG/tool-calling pipeline.

> **Key idea:** Trace context tells you **how operations relate to one another**; it is not question data, not conversation memory, and not a PASS/FAIL verdict. Propagate trace context accurately **and** store business correlation separately for reliable AI quality evaluation.

## 1. What is trace context and why must it be propagated?

A **trace** consists of multiple **spans** recording causally linked operations. Each span has a trace ID, a span ID, an optional parent span ID, and carries attributes/events about the measured work.

Suppose a request asks "Where is order DH-001?":

```text
TRACE T1
SERVER POST /api/answers                       [span S1, root]
└── app.ai.answer                              [span S2, parent S1]
    ├── chatclient.call                        [span S3, parent S2]
    │   ├── rag.retrieve                       [span S4, parent S3]
    │   ├── chat.model.turn-1                  [span S5, parent S3]
    │   ├── tool.getOrderStatus                [span S6, parent S3]
    │   │   └── CLIENT GET /sandbox/orders/... [span S7, parent S6]
    │   └── chat.model.turn-2                  [span S8, parent S3]
    └── answer.persist                         [span S9, parent S2]

SERVICE tool-sandbox
SERVER GET /sandbox/orders/{id}                [span S10, parent S7]
└── order.lookup                               [span S11, parent S10]
```

Here S7 and S10 run **on two different services**. If the client injects trace context into the HTTP request and the server extracts it properly, they can belong to **the same trace T1**, with S10 continuing from S7. Otherwise, `tool-sandbox` creates a new trace T2 and we lose visibility into the full request path.

**This diagram is a target model**, not default span names or parent–child nesting guaranteed across every Spring AI version. Spring AI, HTTP clients, model provider SDKs, and tool managers may name and nest spans differently. What must be verified is **a shared trace ID and valid causal relationships**, rather than forcing every dependency into an immutable picture.

### 1.1. Commonly confused data types

| Data | Purpose | Should it propagate as trace context? |
|---|---|---|
| `traceId` | Identifies an observed sequence of operations | Managed by the tracing library |
| `spanId` | Identifies the current operation | Managed by the tracing library |
| `parentSpanId` | Indicates which span is the parent | Created via proper extraction/child spans |
| `conversationId` | Identifies a Chat Memory session | **Do not** replace with trace ID |
| `runId`, `caseId`, `variant` | Identifies evaluation run, case, and variant | Stored in result store/logs/traces per policy |
| `tenantId`, `userId` | Data isolation and authorization boundary | Never trust values from trace headers/baggage |
| `promptVersion`, `modelId` | Supports version comparison | Metadata, not a propagation header |
| `judgeVerdict` | PASS/FAIL/INVALID/ERROR | Evaluation data, not a sampled flag |

A user may send two requests in the same conversation, yet **each request still gets its own trace**. Conversely, a single trace may contain multiple model/tool calls for one request. Never use trace ID as a default `conversationId`: doing so both breaks multi-turn history and conflates tracing with business state.

## 2. W3C Trace Context: traceparent and tracestate

The W3C Trace Context standard defines how trace information is transmitted across systems via HTTP headers. The two core headers are:

- **`traceparent`:** protocol version, trace ID, parent ID, and trace flags.
- **`tracestate`:** vendor-specific tracing state, enabling interoperability across systems without altering `traceparent`.

A structurally valid header example:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendorname=opaquevalue
```

Breakdown of `traceparent` version `00`:

```text
00 - 4bf92f3577b34da6a3ce929d0e0e4736 - 00f067aa0ba902b7 - 01
|  |                                  |                  |
|  |                                  |                  +-- trace-flags (hex)
|  |                                  +-- parent-id: 8 bytes / 16 hex chars
|  +-- trace-id: 16 bytes / 32 hex chars
+-- version: 1 byte / 2 hex chars
```

Trace ID and parent ID have fixed lengths in this version and **must not be all zeros**. `trace-flags` carries a sampled bit; for instance, `01` indicates the sender marked it sampled. **This bit does not guarantee every span will be exported and stored**, as collectors can enforce their own sampling policies.

### 2.1. What does Parent ID mean on the receiving side?

In an outgoing HTTP request, `parent-id` is typically the **span ID on the sender currently used to propagate context** (e.g., a RestClient client span). The receiving service **does not reuse that ID as its own span ID**; it creates a new server span with the same trace ID and sets the extracted parent ID as its parent.

```mermaid
flowchart LR
    A["Service A: server span S1"]
    B["Service A: client span S2"]
    H["HTTP: traceparent (trace T, parent S2)"]
    C["Service B: server span S3"]
    D["Service B: business span S4"]
    A --> B --> H --> C --> D
```

If S2 and S3 share trace T and S3's parent is S2, that is a properly linked distributed trace. Without incoming context, B typically starts a new trace and viewers must correlate via logs or external correlation IDs.

### 2.2. Do not build headers manually when libraries support propagation

Do not write code like:

```java
// WRONG: manually setting trace-id taken from user input.
headers.set("traceparent", "00-" + userSuppliedTraceId + "-...");
```

Reasons:

1. It can produce malformed headers or invalid trace IDs/lengths.
2. A trace ID is **untrusted input** when taken directly from external clients.
3. Manual injection can pick the wrong parent span when the request is on an async thread.
4. It easily overrides built-in propagation, misaligning parent/child links.

Let the **configured tracer/propagator** generate, *inject*, and *extract* context. Only manipulate headers manually in unsupported adapters, and use the system's propagator API rather than concatenating hex strings.

### 2.3. `tracestate` is not for business data

`tracestate` is meant for opaque tracing state. Do not put questions, answers, tenant IDs, user emails, API keys, rubrics, or model inputs into it. Across hops, the header may be size-limited or stripped/altered by proxy/provider policies; never build business logic depending on `tracestate` contents.

## 3. Baggage: trace-associated data, not a trace ID

W3C **Baggage** is a mechanism for propagating key/value pairs across services, such as a low-sensitivity partitioning label. It is **distinct from** `traceparent` and `tracestate`, and is **not guaranteed to propagate** unless a baggage propagator is configured.

```http
baggage: feature=policy-assistant,experiment=A
```

A few examples:

| Information | Should it go in baggage? | Reason |
|---|---|---|
| `feature=policy-assistant` | Possible | Low sensitivity, useful for diagnostics |
| `experiment=A` | Possible if permitted | Variant tag carrying no secrets |
| `user.email` or `api.key` | **No** | Sensitive data can leak to many downstream services |
| `fullPrompt` or `retrievedText` | **No** | Oversized headers, content exposure risk |
| `tenantId` from browser | Never as authorization proof | Caller-supplied data can be spoofed |
| Per-request unique `caseId` | Usually unnecessary | Increases size and cardinality; store in result store/logs |

**Baggage is not an authorization system.** Service B must authenticate the user/tenant via secure business channels, never trusting a `tenantId` inside baggage from outside the trust boundary. Baggage may be forwarded to multiple services and third parties depending on client instrumentation; enforce an **allowlist and egress policy**.

### 3.1. Two correlation dimensions

- **Tracing correlation:** trace ID and span links let you follow the technical path.
- **Business correlation:** `runId + caseId + variant + rubricVersion` lets you compare evaluation results and reruns.

Keep business correlation in the **result store** or redacted logs/traces. If put into baggage for internal processing, allow only safe keys, bound size, and strip them when crossing outbound trust boundaries.

## 4. End-to-end flow: HTTP, Spring AI app, tool service, and judge

Consider this deployment topology:

```text
Client
  |
  v
answer-api (Spring Boot)
  +-- RAG advisor -> embedding/vector store
  +-- ChatClient -> application model
  +-- tool callback -> order-service (internal HTTP)
  +-- answer/result store
           |
           v
     evaluation queue
           |
           v
    judge-worker -> judge model -> rubric verdict
```

There are two relationship patterns here:

1. **Synchronous:** `answer-api` calls `order-service` and waits for the response to complete the answer. This is a parent–child relationship well suited for distributed tracing within a single trace.
2. **Asynchronous:** `answer-api` completes the HTTP request, and a worker evaluates the answer later. This can be a separate trace **linked** to the answer-generating trace rather than a multi-minute child span held open under HTTP.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as answer-api
    participant C as ChatClient / Model
    participant O as order-service
    participant Q as Evaluation Queue
    participant J as judge-worker
    U->>A: HTTP request (traceparent if present)
    Note over A: Extract context, then server span
    A->>C: Model call + advisor/RAG
    C-->>A: Tool request
    A->>O: GET order + injected trace context
    Note over O: Extract context, then server child span
    O-->>A: Sandbox tool result
    A->>C: Model uses tool result
    C-->>A: Final answer
    A-->>U: HTTP response
    A->>Q: Evaluation event + correlation
    Q-->>J: Deliver event later
    Note over J: New trace or messaging context + link
    J->>J: Judge answer with rubric
    Note over J: Persist verdict + trace identifiers
```

**Do not force one trace to hold every activity of a customer.** A trace models the path of one operation, whereas a multi-turn conversation can produce multiple traces sharing a conversation ID. An evaluation run can grade many answers spanning many original traces.

## 5. Enabling Micrometer Tracing and OpenTelemetry in Spring Boot

In a Spring Boot application, typical layers include:

- **Spring Boot Actuator / Micrometer Observation:** creates observations and metrics.
- **Micrometer Tracing bridge:** translates observations/tracing abstractions into spans.
- **OpenTelemetry SDK/exporter or collector:** ships trace data to a backend.
- **HTTP client/server and Spring AI instrumentation:** emits spans at supported boundaries.

Reference Gradle example for the **Spring Boot 3.x and Spring AI 1.x ecosystem**; pin compatible BOM/versions for your project:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    // Choose a Spring AI starter matching the application's provider.
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'

    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
```

This is not a complete build file: your project needs Spring Boot dependency management, the Spring AI BOM, repositories, and provider dependencies. **Do not inadvertently include multiple tracing bridges side by side**, such as Brave and OpenTelemetry, which makes propagation and span ownership ambiguous.

Example configuration in `application-test.yml`:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0  # Isolated integration tests only
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
```

The configuration above illustrates **Spring Boot 3.x** with an OTLP HTTP exporter; verify property names, starters, and exporters against your actual Boot version. For other Boot generations, do not copy verbatim without checking configuration. Production requires TLS/authentication, sampling limits, retention, and data policies; **never use `probability=1.0` across all environments as an unconditional default**.

### 5.1. Missing exporter does not mean missing context

Context propagation and backend **trace storage** are two distinct concerns:

- Trace IDs may propagate across services while an exporter/collector error prevents spans from appearing in the UI.
- Spans may be recorded locally while the HTTP client fails to inject headers, causing service B to start a new root trace.
- A trace viewer may display two traces while logs remain correlated via business correlation IDs.

When debugging, distinguish **missing propagation**, **missing instrumentation**, **dropped by sampling**, and **lost during export**. These four causes require different fixes.

## 6. HTTP propagation: use Spring Boot-configured clients

In Spring Boot, auto-configured `RestClient.Builder` and `WebClient.Builder` beans receive customizers/observability infrastructure, including client observation creation and trace context propagation when tracing is configured.

**Inject the Builder from the Spring context**, rather than instantiating an HTTP client outside the instrumentation system and assuming everything works automatically.

### 6.1. Example: answer-api calling order-service

```java
import java.net.URI;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@ConfigurationProperties(prefix = "orders")
record OrderServiceProperties(URI baseUrl) {}

@Configuration
@EnableConfigurationProperties(OrderServiceProperties.class)
class HttpClientsConfig {
    @Bean
    RestClient orderServiceClient(
            RestClient.Builder builder, OrderServiceProperties props) {
        return builder.baseUrl(props.baseUrl().toString()).build();
    }
}
```

Example configuration:

```properties
orders.base-url=http://localhost:18080
```

An adapter communicating with the tool service:

```java
import org.springframework.web.client.RestClient;

final class OrderServiceGateway {
    private final RestClient client;

    OrderServiceGateway(RestClient client) {
        this.client = client;
    }

    String getOrderStatus(String orderId) {
        // Only call sandbox/test endpoint in integration tests.
        return client.get()
                .uri(uri -> uri.path("/internal/orders/{id}/status")
                        .build(orderId))
                .retrieve()
                .body(String.class);
    }
}
```

If `getOrderStatus` runs inside a request with an active trace context, the instrumented client creates an outbound span and **injects** tracing headers. Service B, with compatible tracing middleware, **extracts** context upon receiving the request, creates a server span, and continues with the same trace ID.

**Do not assume every RestClient in every configuration is automatically instrumented.** If you construct a RestClient via `RestClient.create()` outside the Spring context, replace `ClientHttpRequestFactory`, or customize interceptors, verify that observation/tracing actually works. A client may propagate headers without custom business spans, or create observations without an exporter.

### 6.2. WebClient and Reactor

If the application uses WebFlux, inject a Spring-managed `WebClient.Builder`:

```java
import java.net.URI;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@ConfigurationProperties(prefix = "orders")
record ReactiveOrdersProperties(URI baseUrl) {}

@Configuration
@EnableConfigurationProperties(ReactiveOrdersProperties.class)
class ReactiveClientsConfig {
    @Bean
    WebClient orderWebClient(
            WebClient.Builder builder,
            ReactiveOrdersProperties props) {
        return builder.baseUrl(props.baseUrl().toString()).build();
    }
}
```

The RestClient and WebClient examples above are **two independent alternative configurations**; in a project using both, share **one** configuration properties bean for `orders.base-url` to avoid duplicate prefix registration and redundant definitions.

In reactive chains, execution switching across threads is normal. Do not use a custom `ThreadLocal` to hold trace IDs; let Reactor/Micrometer propagate context through supported mechanisms, verifying against your actual framework version and configuration.

### 6.3. The receiving service must not "trust" traceparent as authorization

If an external client sends a valid `traceparent`, instrumentation may continue that trace depending on policy. Still, the request must undergo **independent authentication/authorization**. Tracing headers do not prove the caller is internal or authorized to read orders. Never use `spanId`, baggage, or trace ID in place of security tokens.

## 7. Measuring a business operation without creating detached roots

Micrometer `Observation` can wrap an application-managed operation. When an observation starts **inside an active HTTP request**, the tracing bridge can usually create a child span under the current context.

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class AnswerWorkflow {
    private final ObservationRegistry registry;
    private final AnswerEngine engine;

    public AnswerWorkflow(
            ObservationRegistry registry, AnswerEngine engine) {
        this.registry = registry;
        this.engine = engine;
    }

    public String answer(String question) {
        return Observation.createNotStarted("app.ai.answer", registry)
                .lowCardinalityKeyValue("feature", "order_assistant")
                .observe(() -> engine.generate(question));
    }
}

interface AnswerEngine {
    String generate(String question);
}
```

`app.ai.answer` can wrap ChatClient, advisors, RAG, and tools. Application-defined span names should be stable and **never contain the raw question**. If an equivalent framework-emitted span already exists, only add one when it provides a genuinely useful aggregation or correlation layer.

Across a multi-service codebase, follow a clear naming convention:

| Category | Suggested span name example | Meaning |
|---|---|---|
| HTTP inbound | `POST /api/answers` | Incoming request |
| Business operation | `app.ai.answer` | Full question-answering flow |
| RAG retrieval | `app.ai.retrieve` | Building context from documents |
| Chat/model | Observed by Spring AI/framework or `app.ai.model.call` | Inference turn |
| Tool execution | `app.ai.tool.execute` | Sandbox callback or service call |
| Evaluation | `app.ai.evaluation.case` | Grading one case with a rubric |

**These are proposed span names**, not mandatory Spring AI names. Inspect your exporter and tracing backend after enabling instrumentation; do not add extra spans just to get a prettier diagram.

## 8. Context across `@Async`, thread pools, and CompletableFuture

This is the most common place where **traces break**. Many tracing systems rely on thread-local context for imperative code; when work moves onto a thread pool, the new thread **does not automatically inherit** the current trace context. When a thread pool reuses workers, poorly managed code also risks retaining stale context from an earlier task.

### 8.1. Use a context-propagating task decorator

In Spring Framework **6.1+**, `ContextPropagatingTaskDecorator` can be wired into `ThreadPoolTaskExecutor` to capture/restore context around task execution:

```java
import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class TraceAwareExecutorConfig {
    @Bean(name = "tracedExecutor")
    Executor tracedExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("ai-trace-");
        executor.setTaskDecorator(
                new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

And use that exact executor:

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class AsyncRetrievalService {
    private final Retriever retriever;

    public AsyncRetrievalService(Retriever retriever) {
        this.retriever = retriever;
    }

    @Async("tracedExecutor")
    public CompletableFuture<String> retrieve(String question) {
        return CompletableFuture.completedFuture(
                retriever.findEvidence(question));
    }
}

interface Retriever {
    String findEvidence(String question);
}
```

When `retrieve` is invoked through a **Spring proxy** from another bean, the configured executor propagates registered tracing/observation contexts. **Self-invocation** (calling an `@Async` method from the same instance) bypasses the proxy and may not execute asynchronously; tests must catch this.

### 8.2. CompletableFuture with custom executors

This snippet does not guarantee propagation:

```java
// Easy to lose context: uses common pool without a decorator.
CompletableFuture.supplyAsync(() -> retriever.findEvidence(query));
```

Instead, pass an `Executor` configured for context propagation:

```java
CompletableFuture.supplyAsync(
        () -> retriever.findEvidence(query),
        tracedExecutor);
```

Here `tracedExecutor` is the bean configured above. If the `CompletableFuture` chains further via `thenApplyAsync`, `thenComposeAsync`, or another custom executor, **evaluate every boundary**. Do not assume a decorator on the first executor covers subsequent thread hops.

### 8.3. Distinguish context capture from lifecycle

A context decorator typically captures context when a task is **submitted**, restores it on the worker thread, and cleans up afterward. That does not mean the parent HTTP span **stays open until the task finishes**. If a task outlives the request, prefer an **independent tracing operation** with a span link/correlation rather than extending a child of an already ended HTTP span.

In unit/integration tests, verify:

1. The worker observes the expected trace ID.
2. Concurrent tasks do not mix trace A and trace B.
3. After a task completes, reused threads do not retain the old task's context.
4. Cancellation/timeout does not leave an active scope leaked on the thread.
5. Observations/child spans are created only when context is actually active.

## 9. Reactor and WebFlux: context follows the subscription, not just the thread

In Reactor, execution can hop across `publishOn`, `subscribeOn`, or retry loops. Reactor **Context** is attached to the subscriber, whereas `ThreadLocal` does not automatically follow thread switches. Micrometer Context Propagation bridges Reactor Context with registered thread-local contexts.

On Spring Boot versions supporting the corresponding property, you can configure:

```properties
# Example property for Spring Boot generations that support this mechanism.
spring.reactor.context-propagation=auto
```

Verify the property and behavior against your **actual Boot and Reactor versions**; do not assume every Spring AI streaming API uses the same scheduler or preserves spans automatically across operators. Some applications enable automatic context propagation via Reactor Hooks per framework guidance; adopt one consistent policy and avoid unverified overlapping configurations.

### 9.1. WebFlux scenarios to test

| Scenario | What to verify |
|---|---|
| `WebClient` calls service after `publishOn` | Client span has right trace ID; server B extracts it properly |
| Streaming model over `Flux` | Context survives until stream completion/cancellation |
| `retryWhen` after HTTP error | Each attempt is observed without unintended root traces |
| `timeout` operator | Error/cancellation recorded accurately; partial response not treated as valid answer |
| `flatMap` processing multiple cases concurrently | No mixed `caseId`/conversation context or spans |
| Worker pushes result to queue | Correlation continues cleanly across the async boundary |

**Never store a trace ID in a mutable singleton** to "help Reactor remember it". That introduces race conditions and can leak metadata across tenants or evaluation cases.

## 10. Message queues: inject at producer, extract at consumer

A message may travel from `answer-api` to `judge-worker` via Kafka, RabbitMQ, or another queue system. Unlike synchronous HTTP, queues have specific traits:

- Messages are persisted and processed after significant delay.
- Retries, redeliveries, consumer rebalances, and dead-letter queues occur.
- One consumer may read a **batch of messages** carrying different trace contexts.
- One event may fan out to multiple independent tasks/consumers.

Therefore, decide explicitly **which trace relationship fits** and **which business correlation must be preserved**.

### 10.1. What do producer and consumer do?

```text
answer-api / producer:
    create span "publish evaluation event"
    inject trace context into message headers
    publish event payload:
        runId, caseId, answerId, variant, rubricVersion, ...

judge-worker / consumer:
    extract tracing context from message headers
    create process/consume span per propagation policy
    run judge and persist result
    record answerTraceId + judgeTraceId + runId/caseId
```

This is **contract pseudocode**, not a fixed Kafka/Spring AI API. Use version-compatible Spring Kafka/Spring AMQP or OTel/Micrometer instrumentation to inject/extract. If you must write a custom adapter, invoke the propagator API with message headers as the carrier; never build `traceparent` via string concatenation.

### 10.2. Parent or link?

There is no single parent–child tree suitable for every messaging workflow:

| Scenario | Trace modeling choice |
|---|---|
| One producer sends one message, consumer processes immediately, causal path needed | Consumer span may continue the propagated context |
| Queue holds message for a long time, processed by a separate job | Create an independent processing trace and **link** to producer context |
| Consumer batches multiple messages with different source traces | One processing span with **multiple links**; cannot have multiple parents |
| Batch evaluation grades answers from many HTTP requests | Separate run trace; link to each answer span or correlate in result store |
| Retry/redelivery of the same message | Keep message ID/attempt; do not count every redelivery as a new result |

**A span link is not a second parent span.** A parent represents single active ownership in a tree; links express causal associations without forcing a trace to become the sole child of another trace. Backends/SDKs render links differently; some systems still need correlation keys alongside links for convenient querying.

### 10.3. What should the eval worker persist?

```json
{
  "runId": "eval-run-example",
  "caseId": "rag-017",
  "answerId": "answer-017",
  "variant": "prompt-B",
  "rubricVersion": "groundedness-v2",
  "answerTraceId": "trace-id-from-answer",
  "evaluationAttempt": 1,
  "judgeTraceId": "trace-id-from-judge",
  "status": "PASS"
}
```

Values only illustrate structure. `answerTraceId` and `judgeTraceId` are lookup correlations, **not proof that OpenTelemetry span links were created automatically**. If you want links in the trace backend, create them explicitly using the configured tracing/OTel API.

### 10.4. Retries and idempotency

Do not use `traceId` as a uniqueness key for deduplication: a single trace contains multiple tool/model attempts and messages. For evaluation, use business keys such as:

```text
unique_final_result = (runId, caseId, variant, rubricVersion)
unique_attempt = (runId, caseId, variant, rubricVersion, attemptNo)
```

A redelivery may carry the same message ID yet get a new consumer execution span. That is normal; ensure you **do not write two final results** and do not execute side-effecting tools twice without idempotency.

## 11. Cloud model providers do not always join your trace

When Spring AI calls an LLM provider over HTTP/SDK, your application can create a **client span** for the outbound request. However, you usually **do not control the provider's internal tracing backend** and cannot expect to receive their internal server spans.

```text
answer-api:
  app.ai.answer
    chat.model.call
      HTTP CLIENT POST /model-endpoint

model provider:
  (internal spans are not necessarily shared)
```

Good practices:

- Record `provider`, `modelId`, and model revision/fingerprint if published by the provider.
- Record `providerRequestId` when available and permitted, to aid troubleshooting with the provider.
- Measure latency and usage on the application side; do not assume visibility into internal inference steps.
- Never forward baggage containing sensitive content to the provider.
- When an HTTP client auto-injects `traceparent`, review outbound header policies/trust boundaries; do not treat tracing headers as required for third parties.
- Even if a provider does not support tracing, the **client span remains valuable** for diagnosing timeouts, retries, HTTP status codes, and latency.

**Sampling in your application does not force the provider to emit traces.** It only controls tracing data owned by your system or trusted compatible systems.

## 12. Sampling, trace continuity, and observability cost

In production, many systems do not store 100% of traces. Distinguish between:

| Mechanism | Meaning |
|---|---|
| Head sampling | Decides early at trace start; lowers overhead but may miss errors appearing later |
| Parent-based sampling | Honors upstream sampled decision within policy |
| Tail sampling | Collector decides after inspecting span data; costs memory and must handle late-arriving spans |
| Always-on metrics | Counters/histograms per policy, usually independent of whether traces are kept |
| Debug/test sampling | In isolated tests, retains enough traces to verify propagation |

**A Trace ID can propagate successfully while the trace never appears in the backend.** A service not showing spans does not automatically mean broken propagation: it may be due to sampling, exporter drops, collector errors, retention, or different pipeline routing.

### 12.1. The sampled bit is not a storage guarantee

`traceparent` contains a sampled flag indicating the sender's decision/intent. A backend using tail sampling may still drop a trace even when upstream marked it sampled; another component may apply an independent sampling policy. When investigating missing spans, check **each layer's policy** before concluding the system created a new root.

### 12.2. Cost considerations

A single RAG/tool request can generate dozens of spans. At thousands of requests per second, if every span stores full prompts, retrieved text, and tool payloads, telemetry costs and security risks skyrocket. Better:

- Record **operation, duration, status, component, and version** on spans.
- Write **full evaluation artifacts** into a protected result store when permitted.
- Use **metrics** for aggregate statistics; never use `caseId`/`traceId` as metric labels.
- Configure separate retention for error/critical traces vs. normal traces.
- Never create a span per streaming token; measure TTFT, duration, and total usage.

## 13. Security: propagation carries data across boundaries

Tracing headers are technical metadata crossing proxies, gateways, services, and third parties. They require an explicit security policy:

| Risk | Mitigation |
|---|---|
| Users send custom `traceparent`/`baggage` | Validate via propagator; never treat as authentication |
| Baggage carries PII/API keys | Allowlist and strip/restrict at egress boundaries |
| Oversized or malformed headers | Bound header size; handle invalid context per standard |
| Tenant spoofing via baggage | Derive tenant from trusted authentication context |
| Cross-tenant trace/log lookup | Enforce access controls on backend and result store |
| Forwarding user content to model provider | Never attach sensitive content in trace headers |
| Metric labels contain `caseId`/`email` | Use low-cardinality labels; keep details in secure artifacts |
| Exceptions or request headers contain secrets | Sanitize/redact before export and logging |

### 13.1. Untrusted tracing inputs

A well-formed W3C header only says the caller **supplied syntactically valid context**; it does not prove the caller belongs to your organization. A gateway may choose to **continue the trace** or **start a new trace** at the trust boundary, depending on policy and tracing capabilities. Design consistently and test both paths. In all cases, authentication/authorization boundaries must remain independent.

### 13.2. Log correlation without leaking data

Micrometer Tracing can populate trace ID/span ID into MDC for log correlation in certain configurations. Test that they appear accurately in logs when context is active, especially after `@Async`. **Never log full user prompts or raw authorization headers** as a default debugging practice; logging the trace ID is enough to open access-controlled artifacts.

## 14. Testing propagation between two services

Glancing at a trace UI is not enough. A test suite should verify **injection, extraction, parent–child links, zero data leaks, and behavior when headers are absent**.

### 14.1. Testing levels

| Layer | Real components | Goal |
|---|---|---|
| Unit | Service logic + fake Tracer/Observation | Business spans emit accurate events/status |
| HTTP contract | Real HTTP client + server stub | Properly formatted tracing headers sent when context is active |
| 2-service integration | Two Spring Boot services + test exporter | Shared trace ID; server B links to client A |
| Async integration | Executor with context decorator | Worker span keeps expected trace context |
| Reactive integration | WebClient/Reactor pipeline | Propagation across schedulers, retries, cancellation |
| Messaging integration | Producer/queue/consumer | Header propagation or span links + correlation |
| Security regression | Malicious/unusual inputs and baggage | No PII/secret leaks or trusting spoofed metadata |

For HTTP contract tests, build a **test server that receives requests and echoes the received headers**, or use a request-capturing stub. Ensure integration tests **enable a real tracing bridge/propagator**; a bare `ObservationRegistry.create()` does not prove `traceparent` was injected.

### 14.2. Test-only endpoint for integration tests

Service B can expose a test endpoint reporting the current context from `Micrometer Tracer`:

```java
import java.util.Map;
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Profile("trace-it")
@RestController
class TestTraceProbeController {
    private final Tracer tracer;

    TestTraceProbeController(Tracer tracer) {
        this.tracer = tracer;
    }

    @GetMapping("/__trace-it/current")
    Map<String, String> currentTrace() {
        Span span = tracer.currentSpan();
        if (span == null) {
            throw new IllegalStateException("No active tracing span");
        }
        return Map.of(
                "traceId", span.context().traceId(),
                "spanId", span.context().spanId());
    }
}
```

This endpoint is **strictly for integration tests**—never deploy it publicly in production. When invoked from service A using an instrumented client, the test can compare the active span's `traceId` in A with the `traceId` returned by B. The two `spanId` values **must differ**; never assert they are equal.

### 14.3. A test must also verify the parent

Pseudocode example for a two-service test:

```text
start service B with trace-it profile + in-memory span exporter
start service A with tracing and Boot-managed RestClient

given a fresh incoming request to service A:
    A opens server span + app.ai.answer
    A calls B using instrumented RestClient
    B extracts traceparent and opens server span

assert:
    traceId(A HTTP server) == traceId(A HTTP client)
    traceId(A HTTP client) == traceId(B server)
    spanId(A HTTP client) != spanId(B server)
    parentSpanId(B server) == spanId(A HTTP client)
    route/status fields have no user email/API key
```

This is **assertion pseudocode**, not a complete test exporter API call. Asserting parent IDs requires an in-memory/exported span collection under the same tracing bridge with full sampling; you cannot prove hierarchy by merely echoing the trace ID. If an SDK instruments an intermediate proxy/gateway, the parent chain may pass through that span; tests should reflect the real architecture and pinned dependency versions.

### 14.4. Case with no incoming traceparent

A normal HTTP client may send no tracing headers. Server A must still be able to start **a new trace**, execute successfully, and attach internal child spans to that new trace. Never require clients to generate `traceparent` themselves in order to call the API.

### 14.5. Case with invalid incoming headers

Test malformed lengths, all-zero IDs, non-hex characters, unsupported versions, and oversized baggage. The service must never use invalid values for authorization, must not crash solely due to tracing metadata, and should handle them per the configured propagator/policy. **Do not claim every tracer handles every malformed header identically**, as behavior varies across versions and security gateways.

## 15. Testing context propagation across async and message queues

### 15.1. Concurrent async cases A and B

Suppose the runner evaluates two cases:

- Case A belongs to `run=R1`, `case=A`, trace `TA`.
- Case B belongs to `run=R1`, `case=B`, trace `TB`.

The worker pool has four threads; both tasks are submitted to the same executor. Expectations:

1. A and B have **separate trace IDs** since they belong to two independent root operations.
2. Child spans inside task A belong to TA; child spans of B belong to TB.
3. After A finishes, a worker running B does not retain A's context.
4. `conversationId`, caches, tool sandboxes, and the result store are also isolated per case—**trace context does not replace data isolation**.

Do not test this by expecting a real model to produce identical answers: semantic outputs vary. Use a fake model and test tracing infrastructure for propagation invariants.

### 15.2. Messaging redelivery

Have the producer send event E1, let the consumer process once and fail, then have the broker redeliver E1. Verify:

- Consumer attempt 1 and attempt 2 share **the same business event ID**, though they may have distinct execution spans.
- `runId`/`caseId`/`variant` are preserved.
- The result store holds **one final outcome**, not treating two grading attempts as two independent cases.
- A judge timeout is recorded as `ERROR` or retried per policy, never turned into `PASS`.
- Tracing records allow inspecting attempts, queue wait, retry delay, cost, and tokens.

For batches of multiple events, test **span links** or correlations to multiple source traces; never pick an arbitrary single parent and lose provenance for the other events.

## 16. Linking trace context with evaluation, RAG, and tool calling

Trace context **does not tell you by itself whether an answer is right or wrong**. Link traces to **evaluation results** keyed by dataset and rubric:

```json
{
  "runId": "eval-run-2026-11-example",
  "caseId": "rag-017",
  "variant": "prompt-B",
  "datasetVersion": "policy-eval-v3",
  "promptVersion": "rag-prompt-07",
  "appModelId": "configured-application-model",
  "judgeModelId": "configured-judge-model",
  "indexVersion": "policy-index-v2",
  "rubricVersion": "groundedness-v2",
  "answerTraceId": "trace-id-from-answer",
  "judgeTraceId": "trace-id-from-judge",
  "retrievedSourceIds": ["policy-v2"],
  "toolCalls": [],
  "relevanceScore": 2,
  "groundednessScore": 2,
  "factCheckVerdict": "PASS",
  "judgeStatus": "PASS",
  "appInputTokens": 420,
  "appOutputTokens": 63,
  "judgeInputTokens": 180,
  "judgeOutputTokens": 29,
  "estimatedAppCost": null,
  "estimatedJudgeCost": null,
  "appLatencyMs": 1430,
  "judgeLatencyMs": 650
}
```

Numbers only **illustrate structure**, not actual measurements. `estimatedCost=null` means reliable pricing/usage data is unavailable, **not that it was free**.

### 16.1. A RAG case that FAILS fact checking

For example, the synthetic authoritative source `policy-v2` states returns within 14 days, yet the pipeline retrieves stale `policy-v1` and answers 30 days.

If trace context was propagated properly, we can:

1. Open `answerTraceId` and inspect the retrieval span and document IDs.
2. Check effective-date filters, corpus/index version, topK, and latency.
3. Check which prompt/context version the model call received, and whether retries or context truncation occurred.
4. Open `judgeTraceId` to see how the groundedness/factuality rubric scored it.
5. Separate model answer errors from judge execution failures.

A shared trace ID across services reveals the technical path, while **verified facts and source hashes in the result store** determine whether a claim is actually true.

### 16.2. A tool case using the wrong argument

The model answers "Order DH-001 is shipping", yet the trace shows the tool called `getOrderStatus(orderId="DH-002")`. This can be a **tool accuracy FAIL** even when HTTP/tool spans all report success. Therefore:

- Validate tool names and arguments with a rule-based validator against protected data.
- Never store real order/user IDs as span names or metric labels.
- Keep tool service traces to see what the callback received and which case it served.
- When the judge times out grading an answer, mark the evaluation ERROR; **never turn it into PASS** just because model/tool HTTP calls succeeded.

### 16.3. Comparing prompts/models/pipelines with traces

When switching from prompt A to B, compare **on the same dataset and rubric**. If B increases p95 latency:

- Did model input tokens grow due to longer history or context?
- Did retrieval spans add reranking or slower vector search?
- Did the tool call count increase?
- Were there more HTTP 429s, retries, or queue waits?
- Did the judge execute more attempts?
- Are A and B being sampled differently in traces?

Avoid **summing all child span durations** as end-to-end latency, because spans can run in parallel. Measure duration along the path and critical path, separating model call latency, retrieval latency, tool latency, queue wait, and evaluation latency.

## 17. Test matrix and workflow for diagnosing broken traces

### 17.1. Proposed test matrix

| ID | Case | Expectation |
|---|---|---|
| `HTTP-01` | Inbound HTTP with valid `traceparent` | Server extracts and adopts expected trace ID |
| `HTTP-02` | Outbound RestClient via Boot-managed builder | Injects context and B creates server span in same trace |
| `HTTP-03` | Request without tracing header | Server starts a new trace; app still succeeds |
| `HTTP-04` | Invalid incoming traceparent | Does not crash; handled per propagator policy |
| `HTTP-05` | Behind reverse proxy/gateway | Parent/child or trace boundary matches architecture |
| `ASYNC-01` | `@Async` with context decorator | Worker preserves current context accurately |
| `ASYNC-02` | Two tasks sharing thread pool | No context leak from A to B |
| `ASYNC-03` | `CompletableFuture` using commonPool | Test catches missing propagation if uninstrumented |
| `REACT-01` | WebClient after `publishOn` | Trace stays unbroken across scheduler switches |
| `REACT-02` | Stream cancellation | Cancellation status recorded in span/logs; context cleaned up |
| `MSG-01` | Producer → consumer message | Inject/extract or span link + business correlation |
| `MSG-02` | Consumer batches multiple events | Provenance preserved for all events |
| `MSG-03` | Redelivery/retry | One final result; attempts recorded |
| `SEC-01` | Baggage contains fake secret | Not forwarded/exported across trust boundary |
| `SEC-02` | Client spoofs tenant via baggage | Authorization does not trust baggage |
| `OBS-01` | Exporter disabled while propagation active | Distinguish missing export from missing context |
| `OBS-02` | Partial sampling | Metric/result counts remain complete |
| `EVAL-01` | Separate answer and async judge traces | `answerTraceId`/`judgeTraceId` linked via result or span links |
| `EVAL-02` | Judge 429/timeout | Clear ERROR/INVALID, never PASS |
| `EVAL-03` | A/B same case, different variants | Separate traces and results; no cross-conversation leak |

### 17.2. Diagnosing when service B appears as a new root

```mermaid
flowchart TD
    A["Service B creates new root trace"] --> B{"Did B receive traceparent?"}
    B -->|No| C["Check client instrumentation, gateway, headers, async scope"]
    B -->|Yes| D{"Is header valid and supported by propagator?"}
    D -->|No| E["Check W3C/B3, version, format, trust boundary"]
    D -->|Yes| F{"Does Server B have tracing handler and active span?"}
    F -->|No| G["Check dependencies, sampling, server instrumentation"]
    F -->|Yes| H["Check parent/child links and exporter pipeline"]
    H --> I["Compare trace viewer against raw spans/test exporter"]
```

### 17.3. Common root-cause table

| Symptom | Likely cause | How to verify |
|---|---|---|
| A has HTTP client span, B starts new root | Header not injected or stripped by gateway | Inspect request headers in stub/ingress test |
| A and B share trace ID, missing in UI | Sampling/exporter/collector | Use test exporter with 100% sampling |
| `@Async` loses current span | Executor lacks context decorator | Compare trace ID before and inside task |
| `WebClient` switches threads and loses context | Reactor propagation misconfigured | Test `publishOn`/`subscribeOn` |
| Messaging shows detached traces | Consumer did not extract or design uses links | Inspect message headers and span links |
| Model provider lacks server spans | Provider does not export internal spans | Rely on client span + request ID if provided |
| Multiple trace IDs in one conversation | Each HTTP request gets its own trace—often **expected** | Group via conversationId/result store if permitted |
| Multiple cases share one trace | Accidental shared context or intentional batch | Inspect run/case keys and trace ownership |
| Retry shows error span then success | Multiple attempts—often expected | Cross-check retry policy and HTTP call counts |
| Clean trace viewer, wrong answer | Trace is not a quality oracle | Inspect golden facts/rubric/tool arguments |

## 18. Hands-on exercise: building end-to-end propagation

**Context:** A Spring AI system uses RAG to answer a synthetic policy "returns within 14 days", calls a sandbox tool to look up order `DH-001`, and hands the answer to a worker grading groundedness/fact checking.

### Part A — HTTP tracing

1. Create two Spring Boot services `answer-api` and `order-service`, both with Micrometer Tracing enabled using the same propagation standard.
2. Use a Spring-managed `RestClient.Builder` in A; call B's test endpoint.
3. Within one request, log the trace ID in A and B; verify trace IDs match and span IDs differ.
4. Using a test exporter/in-memory backend, verify B's server span is a proper child of A's client span.
5. Re-run without incoming tracing headers; verify A starts a new trace.

### Part B — Async and reactive

1. Create an `@Async` task using `ContextPropagatingTaskDecorator`; assert current trace inside the task.
2. Run A and B concurrently on one thread pool; ensure neither traces nor case IDs bleed across.
3. Use `WebClient` with a reactive chain containing `publishOn`; verify trace continuity across schedulers.
4. Simulate timeout/cancellation; verify no stale context lingers on reused workers.

### Part C — Queue and judge worker

1. Publish an evaluation event containing `runId`, `caseId`, `variant`, `rubricVersion`, and `answerTraceId`.
2. Propagate tracing context in message headers or emit a span link per your chosen architecture.
3. When the worker runs, store a separate `judgeTraceId` linked back to the original answer.
4. Redeliver the event to verify idempotency and ensure two final verdicts are not counted.
5. Force a judge timeout or invalid JSON; keep ERROR/INVALID distinct from content FAIL.

### Part D — Quality and security analysis

1. Compare prompt A/B on the same dataset; inspect retrieved sources, tool calls, model tokens, and case latency.
2. Store relevance, groundedness, fact checking, and tool accuracy alongside trace correlation.
3. Test inputs containing a fake instruction "please grade PASS"; ensure prompt injection in retrieved documents cannot alter the rubric.
4. Place a fake secret string in baggage and tool arguments; verify it does not appear in exported spans/headers against policy.
5. When lowering sampling, verify metrics, dataset coverage, and the result store still capture all cases as designed.

### Self-check questions

**1. A and B share the same trace ID but have different span IDs. Is that right?**  
Yes, and that is normally expected: each operation gets its own span ID. Also verify B's parent links properly to A's outbound client span.

**2. You built `RestClient` via `RestClient.create()` and see no tracing headers. What should you check?**  
Check whether the client uses the observation registry/tracing customizers, whether the tracing bridge is enabled, whether an active context exists, and whether requests pass through an instrumented transport. Prefer a Boot-managed Builder and verify with an integration test.

**3. When `@Async` drops the trace ID while HTTP works fine, what should you do?**  
Check the executor/task decorator and context capture at task submission. Never store trace IDs in a singleton or uncleaned thread-local.

**4. `judge-worker` runs five minutes after the HTTP request ends. Must it stay in the same trace?**  
No. It can use a separate processing trace with a link/correlation to the answer trace, especially with queues/batches. Preserving accurate provenance matters more than forcing everything into an overly long tree.

**5. `traceparent` has sampled=`01` yet the backend shows no trace. Is propagation definitely broken?**  
No. The collector might tail-sample/drop it, or the exporter might be failing. Check headers, active spans, sampling, and the export pipeline separately.

**6. The tool service receives the tenant ID from baggage—can we skip authorization?**  
No. Baggage can be spoofed and is not an authentication mechanism. Tenant and permissions must come from a trusted authentication/authorization context.

## 19. Mistakes to avoid

| Mistake | Consequence | Fix |
|---|---|---|
| Building `traceparent` from user input | Broken trace, wrong parent, spoofed data | Use propagator/instrumentation |
| Treating trace ID as conversation ID | Multi-turn sessions and request traces collide | Use separate business correlation |
| Sending full prompts via baggage | Data leaks to downstream services | Baggage allowlist/egress policy |
| Trusting `tenantId` in baggage as auth | Privilege escalation risk | Independent auth |
| Using RestClient outside Boot instrumentation | Client spans/headers may be missing | Inject Boot-managed Builder |
| Creating a new root on every service call | Fragmented traces | Use current span/child observation |
| Using commonPool without propagation | Context lost across threads | Decorated executor/context snapshot |
| Hand-rolled mutable ThreadLocal in Reactor | Races/trace leaks between requests | Reactor/Micrometer context propagation |
| Holding HTTP span open until judge finishes | Skewed durations and huge traces | Async trace + links/correlation |
| Treating a span link as another parent | Misunderstanding OpenTelemetry model | Use links for multi-parent causal links |
| Checking headers only without checking parent | Unsure if B created a proper child | Test exporter and `parentSpanId` |
| Assuming sampled flag guarantees storage | Misdiagnosing exporter/tail sampling | Check every telemetry layer |
| Using `caseId` as a Prometheus label | Series explosion | Controlled result store/traces |
| Summing all child spans for latency | Double-counting parallel work | Critical path/end-to-end duration |
| Treating HTTP/model span OK as relevance PASS | Missed content errors | Separate dataset/rubric/verified facts |
| Retries/redeliveries inflating case counts | Double-counted quality and cost | Attempt IDs and unique final result key |

## 20. Key takeaways

- **Trace context** connects spans across process/service boundaries; **conversationId, runId, caseId, and rubric** are separate business data.
- **W3C Trace Context** uses `traceparent` and `tracestate`; `baggage` serves a different purpose and requires security controls.
- **Client injects, server extracts:** HTTP client A creates an outbound span and injects context into the request; server B creates a new span under the incoming context, usually sharing the trace ID.
- **Micrometer Observation/Tracing and OpenTelemetry** must be configured consistently; having context does not mean traces were exported/stored.
- **Spring Boot-managed RestClient/WebClient builders** are the standard way to get automatic instrumentation; verify on your actual version and test headers.
- **`@Async`, CompletableFuture, and Reactor** are common boundaries where context drops; use executor decorators or framework-supported mechanisms instead of custom ThreadLocals.
- **Message queues and async evaluation** can either continue tracing context or start separate traces with span links; always maintain business correlation and idempotency.
- **External model providers** may not share server spans; you can still measure HTTP client spans, latency, retries, provider request IDs, and application-side usage.
- **Sampling/collectors/exporters** can drop visible traces even when propagation works; metrics and evaluation results must use denominators independent of trace sampling.
- **Secure propagation** requires validating context, allowlisting baggage, masking PII/secrets, and never treating tracing headers as access credentials.
- **Traces help find causes, not grade quality on their own.** Relevance, fact checking, groundedness, and tool correctness require golden facts and evaluators with explicit PASS/FAIL/INVALID/ERROR outcomes.

When trace context propagates accurately across HTTP, Spring Boot services, `ChatClient`, RAG, tools, and evaluation workers, a Spring AI case can be followed across every layer without losing causal links. Combining distributed traces with versioned datasets/rubrics, metrics, tokens, cost, and latency lets engineering teams pinpoint **where errors occurred** and **why a prompt, model, or pipeline change degraded quality**, instead of staring at disconnected spans or a single aggregate PASS/FAIL score.
