# Setting Up a Tracing Bridge and Trace Exporter

## 1. Why Does a Spring AI Application Need Distributed Tracing?

A request asking about a return policy may pass through an HTTP controller, a request router, a RAG retriever, a vector store, a chat model, an order-lookup tool, and then back to the model to generate the response. When a user reports "the answer is wrong and took over 10 seconds," looking only at total HTTP duration is not enough to identify the root cause.

In the `SPRING_AI_EVALUATION_OBSERVABILITY` module, we want simultaneously to:

- **Evaluate quality** using datasets, references, and criteria such as relevance, factual correctness, grounding, and tool correctness.
- **Measure operations** using metrics, traces, token usage, cost, and latency.
- **Compare versions** of prompts, models, retrievers, and tool adapters while tracing back to the exact step causing a regression.

**Distributed tracing** links the steps of a request into a correlated span tree/graph, even across multiple services. In Spring Boot, the common bridge is **Micrometer Tracing**: it connects observations from Micrometer Observation to a tracing implementation such as OpenTelemetry or Brave, then ships spans via an exporter to a backend.

| Question | Appropriate Signal | Example |
|---|---|---|
| How much did p95 latency increase over the last 5 minutes? | **Metrics** | HTTP/model/retrieval timers |
| Where was a specific request slow? | **Trace** | Vector search 2 s, chat model 7 s |
| Did the agent call `cancel_order` when the user only asked for status? | **Tool events + trace + evaluator** | Detecting unintended side effects |
| Did the model fabricate a policy condition? | **Gold reference + evidence + evaluator** | Claims unsupported by documents |
| Why did the cost of a flow increase? | **Usage + traces + pricing config** | Agent called the model three times due to retries |

**A trace is not a gold answer.** Traces show what the system did; the evaluator checks that behavior against the test case's correctness conditions. An answer can be fast and have a complete trace yet still be factually wrong.

### Learning Outcomes

After this lesson, learners will be able to:

1. Explain traces, spans, span context, propagation, and sampling.
2. Map out the pipeline `Observation → tracing bridge → exporter → collector/backend`.
3. Choose appropriately between OpenTelemetry/OTLP or Brave/Zipkin without mixing two bridges arbitrarily.
4. Configure a Spring Boot 3.x example with Spring AI to export traces.
5. Verify span linking across HTTP → model/RAG/tool and context propagation across HTTP, threads, or queues.
6. Safely correlate `runId/caseId/attemptId/traceId` from the evaluator to the backend.
7. Control sampling, access permissions, sensitive content, and telemetry costs.
8. Diagnose cases where metrics exist but traces are missing or spans have broken parent–child links.

## 2. Mastering Traces, Spans, and Parent–Child Relationships

| Term | Meaning | Spring AI Example |
|---|---|---|
| **Trace** | The entire execution path of a flow, sharing one trace ID | A single assistant inquiry about an order |
| **Span** | A unit of work with start/end timestamps, name, status, and attributes | HTTP request, vector search, model invocation |
| **Trace ID** | Identifier linking spans belonging to the same trace | Lookup ID in the trace backend |
| **Span ID** | Identifier of a specific span | Span for calling `get_order_status` |
| **Parent span** | Enclosing span providing context for child spans | HTTP request is parent of orchestration |
| **Span attributes** | Metadata attached to a span for filtering/investigation | `operation=rag`, normalized error status |
| **Span events** | Timestamped milestones within a span | Retry started, timeout, fallback |
| **Context propagation** | Carrying trace/span context across threads, HTTP, or services | HTTP client injects `traceparent` |
| **Sampling** | Rules deciding which requests/traces are recorded and exported | Capture 100% locally, bounded percentage in production |

An example trace tree when an agent uses RAG and a tool:

```text
Trace ID: <opaque id, illustrative>
└── HTTP POST /ask                         10.2 s
    └── app.ai.answer                     10.0 s
        ├── rag.retrieve                   0.7 s
        │   └── vector-db.query            0.6 s
        ├── chat-model.call                3.8 s
        ├── tool.get_order_status          0.5 s
        │   └── http.client.order-api      0.4 s
        └── chat-model.call                4.8 s
```

Span names, durations, and ordering are **illustrative**, not guaranteed default spans across every Spring AI version. In practice, a flow may produce fewer or more spans depending on instrumentation, tool loops, streaming, and framework behavior.

### Why You Should Not Arbitrarily Sum All Span Durations

A parent span typically encompasses the duration of its child spans; children may also execute in parallel. Adding every span's duration as if independent can exceed total user wait time. To pinpoint bottlenecks, inspect the **timeline**, parent–child relationships, overlaps, and the critical path.

When comparing two prompt/model configurations, observe overall end-to-end latency with metrics and break down causes with traces—do not merely sum rows in a span table.

## 3. Core Architecture: Observation, Bridge, Exporter, and Backend

In Spring Boot with Micrometer, the path works as follows:

```mermaid
flowchart LR
    A["HTTP / Spring AI / custom Observation"] --> B["Micrometer ObservationRegistry"]
    B --> C["Micrometer Metrics handlers"]
    B --> D["Micrometer Tracing bridge"]
    D --> E["Tracing implementation: OpenTelemetry or Brave"]
    E --> F["Span exporter / reporter"]
    F --> G["OTLP Collector or Zipkin receiver"]
    G --> H["Trace storage & query UI"]
    C --> I["MeterRegistry / metrics backend"]
```

**Each stage has a distinct responsibility:**

1. **Instrumentation/Observation:** the application or library marks an operation as observable.
2. **ObservationRegistry:** coordinates registered `ObservationHandler`s.
3. **Tracing bridge:** connects Micrometer Observation to a concrete Tracer.
4. **Tracer:** creates spans, maintains span context, and enforces implementation-specific sampling/propagation rules.
5. **Exporter/reporter:** transports spans to a receiver or ingestion system.
6. **Collector/backend:** ingests, processes, stores, queries, or visualizes spans.

Simply adding Actuator does not guarantee a tracing bridge is present. Adding a bridge does not guarantee spans are shipped to a backend. And running a backend does not guarantee Spring AI emits all the granular spans the team wants to inspect.

### Distinguishing from Micrometer Metrics Registries

| Component | What Data Does It Export? | Example Dependency/Config |
|---|---|---|
| `micrometer-registry-prometheus` | Prometheus-style **metrics** | `/actuator/prometheus` |
| `micrometer-registry-otlp` | OTLP **metrics** | OTLP metrics receiver |
| `micrometer-tracing-bridge-otel` | **Traces** via OpenTelemetry instrumentation | Paired with a tracing exporter |
| `opentelemetry-exporter-otlp` | **Spans/traces** to an OTLP collector when configured | OTLP traces receiver |
| `micrometer-tracing-bridge-brave` | **Traces** via Brave | Paired with Zipkin reporter when using Zipkin |

In particular, configuring `management.otlp.metrics.export.*` for **metrics** does not create a pipeline for **traces**. Both signal types may share a collector, yet they use separate receivers and pipelines.

## 4. Choosing an Appropriate Tracing Bridge

Micrometer Tracing supports multiple tracing implementations. Two common options in the Spring Boot ecosystem are:

| Option | When Appropriate | What to Manage |
|---|---|---|
| **OpenTelemetry bridge + OTLP exporter** | Organization uses OpenTelemetry Collector or an OTLP-capable backend | Protocol, traces endpoint, TLS/auth, resource/service metadata |
| **Brave bridge + Zipkin reporter** | Organization already operates Zipkin or a Brave-based stack | Reporter, Zipkin endpoint, propagation format, client compatibility |

If the environment already runs an OpenTelemetry Collector, choosing the OTel bridge usually aligns best with the observability architecture. If Zipkin/Brave is already deployed, leverage that infrastructure rather than mandating a brand-new collector.

**Do not add both tracing bridges "just in case."** Auto-configurations can conflict or produce hard-to-control tracing behavior. Select **one primary tracing implementation**, document the choice, and test spans end-to-end.

An OpenTelemetry Java agent or infrastructure-level instrumentation might already create spans beforehand. When combining an agent with Spring Boot/Micrometer, check for **duplicate spans and context propagation** rather than blindly enabling both instrumentation mechanisms for the same operation.

## 5. Dependency Example: Spring Boot 3.x + Micrometer Tracing + OpenTelemetry

This section illustrates a common setup with **Spring Boot 3.x and Micrometer Tracing**. Spring Boot 4.x or future versions may change starters, BOMs, or auto-configuration properties; verify the documentation for your exact version before applying.

### Gradle Groovy DSL

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
```

### Maven

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

These examples assume the project uses Spring Boot dependency management or a compatible BOM to govern versions. Avoid guessing standalone versions and mixing Micrometer/OpenTelemetry artifacts arbitrarily.

**What to verify after adding dependencies:**

- The application starts without `Tracer`/`Exporter` bean conflicts.
- `ObservationRegistry` and tracing integration are actually initialized.
- A tracing exporter compatible with the receiver is active.
- For Spring AI, verify whether model/retriever/tool operations are instrumented by your framework version or supplemented with custom observations.

If dependencies exist without a receiver and export configuration, spans may be created in-process yet never appear in dashboards.

## 6. Configuring OTLP Traces by Environment

### 6.1. Local: Prioritizing Full-Flow Visibility

Example `application-local.yml` for a Spring Boot 3.x version supporting these properties:

```yaml
spring:
  application:
    name: spring-ai-quality-demo

management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
  endpoints:
    web:
      exposure:
        include: health,info,metrics
```

Meaning:

| Key | Role |
|---|---|
| `spring.application.name` | Attaches service identity to observations |
| `management.tracing.sampling.probability: 1.0` | Attempts to sample all traces in controlled local/test runs |
| `management.otlp.tracing.endpoint` | HTTP OTLP receiver address for **traces** |
| `management.endpoints.web.exposure.include` | Selects Actuator HTTP endpoints; does not configure the tracing exporter |

This is an example **for a Spring Boot 3.x release supporting these properties**. Property names and exporter configuration can vary across Boot, Micrometer, and OpenTelemetry versions. If properties are ignored, inspect version metadata and active auto-configuration rather than inventing property names.

`sampling.probability: 1.0` is helpful in exercises with synthetic data and low load. Never blindly copy a 100% rate to production, where span volume, backend cost, and data exposure risk can be substantial.

### 6.2. Production: Secure Routing and Considered Sampling

Illustrative values for a production environment with an internal collector:

```yaml
spring:
  application:
    name: spring-ai-quality-service

management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: https://otel-collector.example.invalid/v1/traces
  endpoints:
    web:
      exposure:
        include: health
```

The `example.invalid` domain is a placeholder, not a real collector. `0.10` is **an example rate**, not a universal recommendation for all workloads. Real services need TLS, identity/mTLS, or auth headers configured via mechanisms supported by the framework and infrastructure. **Never put API keys or tokens into committed YAML files.**

Sampling, retention, and payload limits must reflect traffic volume, observability budget, privacy requirements, and incident investigation needs.

### 6.3. Important Notes on Ports and Transport

| Common Protocol | Standard Port | Endpoint Shape |
|---|---|---|
| OTLP/HTTP | `4318` | HTTP endpoint, e.g., `/v1/traces` |
| OTLP/gRPC | `4317` | gRPC service; does not use `/v1/traces` HTTP path the same way |

These ports are common conventions and **may be changed per deployment**. For example, `management.otlp.tracing.endpoint: http://...:4318/v1/traces` targets OTLP/HTTP in compatible setups; do not swap `4318` for `4317` while ignoring protocol differences. If the backend only supports gRPC or sits behind a special proxy, select the matching exporter/configuration and verify transport end-to-end.

## 7. Setting Up an OpenTelemetry Collector to Receive Traces

A Collector is a useful intermediary when an organization wants to centralize receivers, processing, data filtering, and backend export. A typical flow:

```text
Spring Boot + OTel bridge
  -> OTLP trace exporter (HTTP)
  -> OpenTelemetry Collector receiver
  -> Processor (batch, policy-based filtering)
  -> Trace backend (e.g., Jaeger-compatible backend)
  -> Query by traceId / service name
```

### Minimal Collector Configuration for Local Practice

The conceptual example below uses a modern collector with the `debug` exporter:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

**Use this configuration only with synthetic data locally or in an isolated environment.** Binding the receiver to `0.0.0.0` listens on all interfaces in the runtime environment; restrict access via firewall/container networks and never expose it directly to the Internet. The `debug` exporter writes span details to logs; never use it as a production storage solution when sensitive payloads may be present.

This is not a full trace backend. Long-term trace search requires an exporter to a storage system with a query UI, access control, retention limits, and ingestion safeguards.

### What `localhost` Resolves To Depends on Where the App Runs

- **App and collector on the same host:** `localhost:4318` may work.
- **App in a different container from the collector:** `localhost` inside the app container points to itself, not the collector; use the service name and internal network.
- **App in Kubernetes:** use Service/namespace/port per manifests and network policies.
- **Through a gateway/proxy:** check path, TLS, proxy timeouts, and authentication rules.

A classic error is seeing the collector running on the host while the containerized app reports connection refused because the endpoint targets the wrong network namespace.

## 8. Alternative Path: Brave Bridge and Zipkin Reporter

If the organization already runs Zipkin, you can select Brave via Micrometer Tracing instead of the OTel bridge.

Gradle example for the **Brave + Zipkin** path:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-tracing-bridge-brave'
    runtimeOnly 'io.zipkin.reporter2:zipkin-reporter-brave'
}
```

For Spring Boot 3.x releases compatible with Zipkin auto-configuration, an illustrative endpoint configuration is:

```yaml
spring:
  application:
    name: spring-ai-quality-demo

management:
  tracing:
    sampling:
      probability: 1.0
  zipkin:
    tracing:
      endpoint: http://localhost:9411/api/v2/spans
```

Verify dependency and property names for your specific Boot/Micrometer/Zipkin versions. Do not combine this Brave snippet with the OTel snippet above in the same application expecting the framework to guess which one to use.

### How Do OTel and Brave Differ?

Both conceptualize traces and spans similarly, but differ in implementation, exporters, default/configurable propagation formats, and downstream ecosystems. When switching bridges, verify:

- Parent–child relationships across HTTP, Spring AI, and HTTP clients.
- Cross-service propagation format: W3C Trace Context or B3 when configured.
- Span names and attributes after switching.
- Whether instrumentation libraries produce duplicate or missing spans.
- Whether sampling, error recording, and exporters preserve cross-service traces.

Never compare span counts alone and conclude a new bridge is better. An implementation can emit more granular spans yet still hinder root-cause analysis if context breaks.

## 9. Sampling: Capturing Enough Diagnostic Data Without Overloading

**Sampling** is the process of selecting which traces are recorded or exported. It directly governs your ability to observe a specific failure.

| Approach | How It Works | Pros/Cons |
|---|---|---|
| **Head-based sampling** | Decides early, typically at trace start | Low overhead, but may miss traces whose errors occur later |
| **Parent-based sampling** | Children follow the parent trace's sampling decision per policy | Keeps trace trees consistent when context propagates properly |
| **Tail-based sampling** | Decides after spans arrive, usually at the collector | Can prioritize error/slow traces, but needs dedicated resources and pipelines |
| **100% local** | Captures everything under light test loads | Easy to debug; unsuitable as a high-traffic production default |

**Key point:** if the application-side sampler **never created or recorded** spans for a trace, a downstream collector cannot "recover" spans that were never sent. For tail sampling to keep error/slow traces, upstream paths must forward spans to the collector according to the designed policy.

### How to Determine Sampling Rates

There is no single optimal probability. Evaluate:

1. Request rate per second, average spans per request, volume, and retention.
2. Which failure modes must be captured reliably: unauthorized side effects, timeouts, missing evidence?
3. Do you need to trace a rare bug over a short window or only analyze trends?
4. Does the backend support tail sampling and error/latency prioritization?
5. Is user data present inside spans?
6. Do dashboards rely on **metrics** for p95/error rate rather than miscomputing them from sampled traces?

**Never treat p95 latency over a biased set of sampled traces as the p95 of all traffic.** Properly instrumented metrics (with appropriate aggregation) belong on operational distribution dashboards; traces explain representative or anomalous requests.

### With an Evaluation Runner

In staging using synthetic data and a bounded suite, sampling can be set high so every `runId/attemptId` has a trace. When running a million cases or sensitive documents, data and budget limits still apply. Evaluator PASS/FAIL verdicts must exist **independently of whether a span was sampled**.

## 10. Context Propagation Across HTTP and Asynchronous Boundaries

A trace is only useful if spans from the same request remain linked. When an application calls downstream services, **trace context** must cross boundaries.

### HTTP Propagation

W3C Trace Context uses headers such as `traceparent` to correlate calls across two systems. When HTTP clients and servers are properly instrumented by the framework, headers can be injected and extracted automatically. However, **not every hand-rolled client** behaves the same way.

Example:

```text
Service A: HTTP request span (traceId = T)
  -> HTTP client injects traceparent
Service B: HTTP server extracts traceparent
  -> Service B creates a child/remote-parent span in the same trace T
```

If Service B starts a brand-new trace, check whether proxies preserve the header, whether both client and server are instrumented, and whether propagation formats match on both sides.

### Across Thread Pools, `@Async`, Queues, or Reactive Chains

When work hops to another thread, `ThreadLocal` context may not follow automatically across custom `ExecutorService`s. Likewise, message queues must carry trace context in message metadata. With Reactor/WebFlux, context propagation depends on reactive setup and library support.

Do not stuff trace IDs into global variables to "pass them manually"; use framework-supported propagators and context hooks:

- Use HTTP clients supported by Spring Boot/instrumentation.
- For custom executors, verify context capture/restore and cleanup boundaries.
- For message queues, propagate context via protocol-safe headers/metadata.
- For WebFlux, use proper reactive observability setup rather than assuming servlet MDC works unchanged.

### Propagation Headers Are Not Authorization Proof

A Trace ID or `traceparent` is **not** an access token and does not prove a user is authenticated or authorized to view an order. Never use trace context in place of authorization. Conversely, never place tokens, API keys, or personal data into `baggage` or telemetry headers.

## 11. Inspecting Spring AI Spans: Do Not Guess Names

In a Spring AI pipeline, observable operations can include the chat model, certain advisor steps, retrieval/vector stores, and tool execution. However, **the actual emitted spans depend on the Spring AI version, provider, instrumented components, and specific call path**.

| Layer | Expected Signal | If Missing |
|---|---|---|
| **HTTP entry** | Server span for `/ask` or similar route | Check web instrumentation, sampling, and export |
| **Application orchestration** | Span wrapping the answer flow | May need a custom `Observation` |
| **Chat model** | Span for the model call or corresponding operation | Check Spring AI/client/provider and observation configuration |
| **Retriever/vector store** | Query or search span | Check vector store library, custom wrappers, index config |
| **Tool invocation** | Tool call span or HTTP client span to tool backend | Check tool wiring, instrumentation, and context |
| **Evaluator** | Runner span if instrumented | Evaluator may run externally; correlate separately |

Avoid manually creating spans for every trivial method; traces with thousands of noisy micro-spans obscure insight. Prioritize meaningful transitions: retrieval, model, tool, retries/fallback, and evaluation.

### Streaming and Multi-Turn Model Loops

With streaming, **time-to-first-token** and **total response completion time** can differ sharply. A model may emit the first token quickly yet finish slowly. Define clearly what each timer/span measures:

- Total time from request receipt until stream completion.
- Provider invocation duration and time-to-first-token if instrumented.
- Number of model turns in an agent loop.
- Tool duration and retry delays.

Do not assume a single model span always equals total user wait time, or that token usage is always populated across all streaming modes.

### RAG Grounding and Traces

A retrieval span can show the query, duration, result count, or permitted document IDs. It **does not automatically verify whether the answer is supported by evidence**. To score grounding, the evaluator must compare claims against the actual retrieved documents plus the case's gold evidence.

## 12. Adding Custom Observations When Business Spans Are Missing

Suppose the framework does not yet emit a span at the `RAG answer` orchestration layer. You can wrap this flow in an `Observation`. Illustrative Java code using standard Micrometer Observation APIs:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class ObservedRagFacade {
    private final ObservationRegistry observationRegistry;
    private final RagAnswerService ragAnswerService;

    public ObservedRagFacade(
            ObservationRegistry observationRegistry,
            RagAnswerService ragAnswerService) {
        this.observationRegistry = observationRegistry;
        this.ragAnswerService = ragAnswerService;
    }

    public String answer(String question) {
        return Observation
            .createNotStarted("app.ai.rag.answer", observationRegistry)
            .lowCardinalityKeyValue("pipeline", "rag")
            .observe(() -> ragAnswerService.answer(question));
    }
}
```

`RagAnswerService` is a **hypothetical business service of the project**, not a built-in Spring AI class. This snippet shows how to wrap an operation; actual API and tracing behavior depend on versions and configured `ObservationHandler`s.

### Why Use Observation Instead of Manually Logging Arbitrary Trace IDs?

`Observation` integrates with both metrics and tracing handlers, managing scopes and timing across the observation lifecycle. When a tracing bridge is active, the observation can produce a span; when metrics handlers are active, it can produce corresponding aggregate measurements.

However, **writing `Observation.createNotStarted` does not guarantee spans appear in the backend**. Verify the bridge, sampling, reporter, and collector. Never wrap two identical instrumentation layers around the same step and count their durations as two independent costs.

### Low-Cardinality Tags and Private Data

`pipeline=rag` is a low-variance tag value. By contrast:

```text
NO: user_message = "Order of Nguyen Van ...?"
NO: order_id = "real order ..."
NO: api_key = "..."
NO: prompt_text = "...private content..."
```

Some high-cardinality attributes may be appropriate **inside access-controlled spans** when needed for diagnostics, subject to privacy and cost review. Never push them into metric labels, and never assume raw PII is safe merely because it lives in a trace rather than Prometheus.

## 13. Capturing Trace IDs to Link with the Evaluator

During an evaluation run, the runner may record:

```yaml
evaluationResult:
  runId: eval-2026-11-27-prompt-b
  caseId: rag-return-042
  attemptId: 3
  datasetVersion: "1.2.0"
  rubricVersion: "v4"
  candidate:
    promptVersion: prompt-b
    modelConfigVersion: model-config-7
    indexVersion: index-v9
  score:
    relevance: 0.9
    factualCorrectness: 1.0
    hardGatePassed: true
  observability:
    traceId: "<opaque trace id>"
    latencyMs: 1870
    inputTokens: null
    outputTokens: null
    estimatedCost: null
```

This is a **custom-designed schema**, not real output or a Spring AI API. Token/cost fields remain `null` when insufficient data is captured; never fill in guessed numbers.

### Example Reading the Trace ID in Application Code

With Micrometer Tracing and a configured `Tracer` bean:

```java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import org.springframework.stereotype.Component;

@Component
public class TraceReference {
    private final Tracer tracer;

    public TraceReference(Tracer tracer) {
        this.tracer = tracer;
    }

    public String currentTraceIdOrNull() {
        Span span = tracer.currentSpan();
        return span == null ? null : span.context().traceId();
    }
}
```

This illustrative snippet does not guarantee a current span always exists; outside an instrumented tracing scope, or under different sampling/configuration, no span may be active. When an external runner invokes the app from another process, pass a **safe correlation ID** and resolve the trace reference from the trace backend rather than assuming both processes share one thread/context.

### Linking Information Without Leaking Data

- In a permissioned **result store**, store `runId + caseId + attemptId + traceId`.
- In the **trace backend**, record approved test metadata such as `environment=staging` and `pipeline=rag` if needed.
- On the **metrics backend**, use bounded tag groups; never push individual `caseId`/`traceId` values into time series.
- If traces are sampled, the runner still persists evaluation results; a trace ID simply might not resolve in the backend when that trace was not exported.

An erroneous tool call must be scored from **tool events or simulated state**, even if the trace was not sampled. Never depend exclusively on trace presence to determine hard gate PASS/FAIL.

## 14. Observing Tokens, Cost, and Latency Together with Traces

A trace can explain why a request triggered multiple model calls, yet a trace itself does not guarantee billing accuracy. Calculating cost requires actual token/unit usage and applicable pricing.

| Data | Recommended Source | Note |
|---|---|---|
| Request end-to-end latency | HTTP/application timer | Use for p50/p95 across a defined distribution |
| Model invocation duration | Model observation/span | May differ from total user wait time |
| Retrieval duration | Retrieval observation/span | Avoid double-counting nested durations |
| Tool duration/retries | Tool event/span + retry count | Count actual invocations |
| Input/output token usage | Provider usage metadata if available | Not always returned in streaming or by all providers |
| Estimated cost | Usage + model-specific pricing + timestamp | Document assumptions; never fabricate prices |
| Evaluation quality | Gold reference, rubric, and observed result | Cannot be inferred from latency/traces |

### Diagnostic Example

Prompt B increases factual correctness from 88% to 92% on the same hypothetical suite, yet p95 latency rises from 1.6 s to 3.2 s. A sampled trace shows:

- Previously 4 chunks were retrieved; now 10 chunks are retrieved.
- The model receives a larger context and responds more slowly.
- An extra tool call occurs to verify information.

This is a **testable hypothesis**, not a final verdict from a single trace. Inspect metric distributions and multiple representative traces, then compare on the same dataset, rubric, and model/index/tool fixtures before deciding whether the trade-off is acceptable.

**Traces explain; metrics quantify trends; evaluators judge correctness.**

## 15. Protecting Data in Spans and Trace Export Systems

Traces can contain richer data than metrics, so govern them as access-controlled operational data.

| Surface | Risk | Mitigation |
|---|---|---|
| User input/history | PII and private conversation details | Do not record raw payloads by default; minimize data |
| Prompt/completion | Internal secrets, RAG documents, user content | Control capture settings, permissions, and retention |
| Tool arguments | Real order IDs, customer IDs, access tokens | Record operation names/error classes instead of raw payloads where possible |
| Tool results | Addresses, payments, private status details | Record only safe attributes |
| HTTP headers | `Authorization`, `Cookie`, API keys | Never copy into span attributes |
| Baggage/propagation | Personal identifiers crossing services | Carry only essential metadata; never carry secrets |
| Collector debug exporter | Prints spans to stdout/logs | Use only locally with synthetic data |
| Trace backend UI | Overly broad viewer access | RBAC, private network, TLS, retention/auditing |
| Error details | Stack traces or exception messages containing data | Redact sensitive information before export |

No single regex suffices to declare every prompt or tool response anonymized. With real data, enforce capture restrictions, access controls, minimization, and context-aware review.

### Sampling Is Not a Data Security Control

Lowering sampling from 100% to 10% **does not make retained spans any less sensitive**. You must still inspect span contents and secure transport, collectors, and backends. Even a single sampled trace leaking an access token can have serious consequences.

### When Sensitive Data Is Accidentally Exported

Follow your organization's incident response procedure: restrict access, halt further emission, determine blast radius across exporter/collector/backend, enforce retention or deletion where supported, and revoke/rotate exposed secrets. Never delete one line of app config and assume existing copies in the trace backend vanished.

## 16. Testing Tracing End-to-End

A verification workflow should use **synthetic data** and requests with known execution paths.

### Step 1 — Confirm Dependencies

Verify Actuator, **one** bridge (OTel or Brave), and the matching exporter are present. Check Boot/Micrometer/Spring AI versions via dependency management; avoid incompatible mixing.

### Step 2 — Stand Up a Local Receiver

Run an OpenTelemetry Collector or OTLP-capable backend reachable on the network. For Zipkin, run the corresponding receiver and configure the Zipkin reporter—do not send Zipkin payloads to an OTLP endpoint.

### Step 3 — Enable Controlled Sampling

In local/staging with synthetic data and light load, you can set a high probability such as `1.0` for easy verification. Never use this as a production default.

### Step 4 — Send a Known Spring AI Request

For example, a RAG query explaining a mock policy; if the pipeline includes a tool, use a **mock read-only** tool and never call APIs with real side effects. Confirm the response and record the attempt ID in the evaluation store.

### Step 5 — Locate Traces in the Receiver/Backend

Verify service name, time window, trace ID, and at least one span for the request. If the collector uses a debug exporter locally, check that output is minimized and shows span ingestion.

### Step 6 — Inspect the Span Tree

Distinguish HTTP, application, model, retriever, and tool spans. Document which spans are actually produced; do not fail the exercise solely because a hypothetical span in documentation is not emitted by that Spring AI version.

### Step 7 — Verify Propagation

If two services are involved, use an instrumented HTTP client or proper propagation. Confirm downstream spans share the upstream trace rather than appearing as two unrelated traces with matching timestamps.

### Step 8 — Test Intentional Errors

Simulate a tool timeout or `NOT_FOUND`. Confirm the operation, normalized error, and duration are visible without leaking raw responses or API secrets.

### Step 9 — Verify Security

Confirm the trace backend/collector is not accessible without authorization, payloads contain no tokens/PII, and the exporter uses a secure transport path. Never open sensitive management endpoints just to debug.

### Step 10 — Link to Quality Evaluation

Store `runId/caseId/attemptId/traceId`, prompt/model/index versions, and evaluator scores. Correlate a FAIL case with its spans to see whether the fault lay in retrieval, the model, the tool, or missing evidence.

## 17. Diagnosing Common Failures When Traces Are Missing or Broken

| Symptom | Likely Cause to Check | Evidence-Based Fix |
|---|---|---|
| `/actuator/metrics` works, but no traces appear | Missing bridge/exporter, sampling, or receiver | Check tracing dependencies and the separate trace pipeline |
| No spans in backend | App not exporting, wrong URL, collector not receiving, auth/TLS error | Step through app → exporter → receiver → backend |
| OTLP exporter reports 404/405 | Wrong path/protocol, sending HTTP to gRPC port | Verify `/v1/traces`, port, and transport |
| Connection refused to `localhost` | App/container and collector are in different network namespaces | Use hostname/service matching topology |
| HTTP span exists, but model span is missing | Spring AI instrumentation absent/inactive in that version | Check version, call path, and add custom observation if needed |
| Tool span starts a new trace | Missing propagation across HTTP/client/thread/queue | Verify W3C/B3 headers and context propagation |
| Every trace has only 1 span | Missing child instrumentation or inactive context | Check `ObservationHandler`s and client instrumentation |
| Only partial request spans appear | Sampling, export drops, or backpressure | Inspect sampling, queues, and collector/backend errors |
| Trace timestamps do not line up | Clock skew, different scopes, or nested spans | Inspect timestamps/timeline; do not blindly sum durations |
| Trace backend has data, yet UI shows nothing | Service name filter, time window, index/retention | Check query parameters and access permissions |
| Duplicate HTTP spans | Double instrumentation from agent + bridge/manual span | Inspect instrumentation model and remove intentional duplication |
| Trace exists, but usage is missing | Provider omits usage or instrumentation doesn't record it | Never fabricate tokens or cost |
| Traces expose prompts/PII | Overly broad attribute capture or debug exporter | Disable raw capture, redact, and remediate exported data |

### Investigate Layer by Layer; Do Not Change Multiple Variables at Once

For instance, when the backend shows no traces, do not simultaneously change the bridge, endpoint, sampling rate, and controller code. Check one step at a time:

1. Is a request instrumented with an active tracing context?
2. Are spans created/sampled?
3. Does the exporter connect successfully?
4. Does the collector receive **traces** on the right receiver?
5. Does the collector pipeline process and export to the backend?
6. Does the backend store data, and does the UI query the right time window/service?

An exporter reporting send success may only confirm the **receiver accepted the batch**, not that the final backend stored and indexed it. Confirm at the final query destination.

## 18. Managing Configuration Across Local, Staging, and Production

| Environment | Bridge/Exporter | Sampling and Purpose | Protection |
|---|---|---|---|
| **Unit test** | In-memory/test tracer if needed; no backend required | Verify observation and propagation logic | Never send data over network |
| **Local** | OTel + local collector or Brave + local Zipkin | Can be 100% for synthetic requests | Bind localhost/isolated network; store no secrets |
| **Staging** | Mirror production to test compatibility | Sampling sufficient to trace versioned evaluation cases | Synthetic data; TLS/auth if shared endpoints |
| **Production** | Approved bridge/exporter + centralized collector/backend | Controlled sampling, retention, and budget | RBAC, mTLS/TLS, egress/network policies |

In staging, test the **true production topology** when separate management ports, service meshes, ingress/gateways, multiple instances, or queues exist. A clean local trace does not prove propagation across a real distributed system.

### Values to Version

- Spring Boot/Micrometer/Spring AI versions and tracing implementation.
- Exporter version and collector configuration version.
- Sampler configuration, propagation format, and endpoint/transport.
- Service name, environment, and deployment release.
- Prompt/model/index/tool adapters and dataset/rubric versions when linked to evaluation.

When upgrading frameworks, avoid hardcoding span names from an older version and labeling new spans "wrong" just because their names changed. Check semantic meaning, parent–child relationships, and diagnostic fields.

## 19. Practical Exercise: Tracing an Inaccurate RAG Answer

Suppose a Spring AI application follows this flow:

1. HTTP `POST /ask` receives the question "Is order DEMO-042 still within the return window?".
2. The retriever finds a hypothetical 72-hour policy.
3. The `get_order_status` tool returns `DELIVERED` without `deliveredAt`.
4. The model generates an answer.
5. The evaluation runner scores that the model **must not assert** whether the order is within or past the window when delivery time is missing.

**Exercise Tasks:**

1. Choose the OTel bridge + OTLP exporter for local use, explaining why Brave should not be added simultaneously.
2. Write Gradle/Maven dependencies and config for local sampling and OTLP/HTTP `4318/v1/traces`.
3. Configure a local collector with a traces receiver and a safe debug backend/log for synthetic data.
4. Add a custom `Observation` named `app.ai.rag.answer` around orchestration if the framework does not already emit one.
5. Send a sample request and inspect the actual HTTP/model/retrieval/tool spans produced.
6. Simulate a tool timeout; confirm the span marks the error without recording raw tokens/API secrets.
7. Compare the trace of the missing-timestamp case against the reference; determine whether the fault lies in the model, tool adapter, or retriever.
8. Link `runId + caseId + attemptId + traceId` in the result store.
9. Run a control case that includes the timestamp to detect overly aggressive model refusals.
10. Reduce sampling in an illustrative production config and explain why sampled traces alone cannot establish overall traffic p95.

### Self-Check Questions

**Question 1:** You have `micrometer-registry-otlp` and an OTLP metrics backend. Do you already have distributed tracing?

**Not necessarily.** You need a tracing bridge, trace exporter, and a matching traces receiver/pipeline.

**Question 2:** Locally you see the HTTP trace, but a tool call made via a custom HTTP client starts a brand-new trace. Where should you look?

**Context propagation:** HTTP instrumentation, headers, thread/scope handling, and propagation formats on both sides.

**Question 3:** The model emits multiple spans, yet the answer fabricates a policy condition. Does the trace mean the evaluation PASSED?

**No.** You must compare outputs and retrieved evidence against the case's reference/rubric and check hard gates.

**Question 4:** Does increasing sampling to 100% automatically make trace data safer?

**No.** It captures more data; you must minimize sensitive content, secure exporters/backends, and enforce retention.

**Question 5:** When a head sampler drops a trace, can a collector tail sampler recover it?

**No.** A collector cannot reconstruct spans that were never generated or sent from upstream.

## 20. Acceptance Checklist for Tracing Bridge and Exporter

- [ ] Clearly distinguished trace observability goals from metrics and evaluation.
- [ ] Selected one primary bridge (OTel or Brave), never enabling two implementations arbitrarily.
- [ ] Actuator, bridge, and exporter/reporter dependencies are compatible with the Spring Boot version.
- [ ] Verified Spring AI observation compatibility across model, retrieval, and tools.
- [ ] Exporter endpoint, protocol, and port match the receiver (OTLP HTTP vs. gRPC, Zipkin vs. OTLP).
- [ ] Collector/backend has a working traces receiver, pipeline, and storage/query layer.
- [ ] Local/staging use synthetic requests with end-to-end traces and sufficient sampling for verification.
- [ ] Production sampling matches traffic/cost/risk rather than copying 100% by default.
- [ ] Traces maintain context and sensible parent–child links across HTTP → application → model/retriever/tool.
- [ ] Verified propagation across HTTP clients, async/reactive boundaries, or queues if applicable.
- [ ] `/actuator/metrics` is not confused with a tracing exporter or an assumed `/actuator/traces` endpoint.
- [ ] Span attributes, headers, and baggage exclude secrets, tokens, personal data, and unauthorized raw prompts.
- [ ] Metric tags exclude per-request `traceId/caseId/userId`.
- [ ] Correlation exists from `runId/caseId/attemptId` to backend traces when sampled.
- [ ] Evaluation PASS/FAIL does not depend on whether a trace was stored.
- [ ] Latency, usage, and cost have clear measurement sources; single traces are not extrapolated to production distributions.
- [ ] Collector/backend access control, TLS/auth, retention, and cost limits are designed.
- [ ] Checked for duplicate spans when combining a Java agent or manual instrumentation.
- [ ] Smoke tests confirm traces are actually queryable in the backend after deployment.
- [ ] After upgrading Boot/Micrometer/Spring AI, span semantics, exporters, and propagation are re-verified.

**Conclusion:** Setting up tracing in Spring AI means building a **verified end-to-end path** from `Observation`, through the tracing bridge and exporter, to a queryable backend—not merely adding dependencies or enabling Actuator. When spans are properly linked, sensitive payloads are protected, and evaluation results correlate to traces, teams can distinguish retrieval, model, tool, and operational faults while balancing accuracy, tokens, cost, and latency across releases.
