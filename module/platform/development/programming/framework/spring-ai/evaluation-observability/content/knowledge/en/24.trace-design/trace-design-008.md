# Avoiding Duplicate Instrumentation When Combining Libraries and a Java Agent

A Spring AI application can simultaneously use Spring Boot Actuator/Micrometer, Micrometer Tracing, the OpenTelemetry SDK, the OpenTelemetry Java Agent, HTTP client/JDBC instrumentations, and observations emitted by Spring AI. Every layer can create spans, emit metrics, or propagate trace context. Without clear ownership boundaries, a single HTTP request can show up as two or three near-identical spans, a single SQL query gets recorded multiple times, metrics are double-counted, and trace trees become unreadable.

This lesson belongs to the **Trace Design** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module. This module evaluates Spring AI application quality with datasets, relevance, fact checking, and RAG/tool-calling tests, while measuring metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions. Therefore, instrumentation must reflect exact real operation counts, show clean parent-child relationships, and preserve provenance needed for evaluation.

After this lesson, you will be able to:

- Distinguish Micrometer Observation, Micrometer Tracing, OpenTelemetry SDK, Java agents, and library instrumentation.
- Spot duplicate spans, duplicate metrics, context propagation conflicts, and duplicate exporters.
- Assign a single instrumentation owner for each operation boundary.
- Combine Spring Boot/Spring AI with a Java agent without instrumenting the same HTTP/JDBC/model call twice.
- Add custom spans only at missing business boundaries.
- Disable or scope down specific instrumentation by package/library when needed.
- Verify trace trees, span counts, parent IDs, metric counts, and propagation after changes.

## 1. Why does duplicate instrumentation happen?

Instrumentation is the mechanism that observes an operation and emits telemetry. It can be introduced from several places:

1. **Framework instrumentation:** Spring MVC/WebFlux, Spring Data, Spring AI, or Micrometer Observation emits observations for framework-managed operations.
2. **Tracing bridge:** Micrometer Tracing connects Observation to a tracing implementation such as Brave or OpenTelemetry.
3. **OpenTelemetry SDK instrumentation:** code or libraries use the OpenTelemetry API/SDK directly to create and export spans.
4. **Java agent instrumentation:** the agent uses bytecode instrumentation to automatically observe HTTP clients, JDBC, messaging, executors, and many other libraries.
5. **Manual instrumentation:** the engineering team creates explicit spans around business operations, retry loops, RAG stages, or tool execution.

Each layer serves a valid purpose. Trouble arises when two layers instrument **the same operation, the same boundary, and the same execution** without a meaningful parent-child distinction.

### 1.1. Example: an HTTP request instrumented twice

Suppose Spring Boot creates a server observation for an endpoint while the Java agent also instruments the servlet server:

```text
SERVER POST /api/answers              [Spring Boot / Micrometer]
└── SERVER POST /api/answers          [OpenTelemetry Java Agent]
    └── app.ai.answer                 [manual business span]
        └── CLIENT POST /v1/chat      [agent HTTP client span]
```

The first two server spans may share the same route, method, status, and nearly identical durations. When both represent the same inbound request, the trace is duplicated. That does not mean every parent-child pair with similar names is wrong; determine whether they measure two distinct operations or repeat the exact same boundary.

### 1.2. Example: an HTTP client instrumented by multiple layers

```text
app.ai.model.generate
  ├── HTTP POST /v1/chat/completions [Micrometer observation]
  │   └── HTTP POST /v1/chat/completions [Java agent]
  └── gen_ai chat operation          [Spring AI instrumentation]
```

If both the HTTP client observation and the agent span measure the exact same outbound request, those two spans are duplicates. The GenAI span may still be needed because it represents the logical model operation carrying attributes like model/provider/token usage. Distinguish a **logical model operation** from a **transport request**.

### 1.3. Duplicates are more than just two spans with identical names

Signals worth investigating:

- Two spans sharing a trace ID, parent ID, near-identical start/end times, and matching attributes.
- One operation appearing twice under two different instrumentation scopes.
- One real HTTP request producing two equivalent client spans.
- One SQL statement recorded twice by datasource instrumentation and agent JDBC instrumentation.
- Request counts doubling after enabling the agent.
- Trace IDs changing midway through one request due to conflicting SDKs/propagators.
- Two exporters shipping identical spans to the backend, duplicating traces even though only one span was created in-process.

Do not judge solely by span name. Compare trace/span IDs, parent IDs, timestamps, instrumentation scopes, resource attributes, span kinds, and actual request counts at the server/provider.

## 2. Distinguishing layers in the Spring ecosystem

### 2.1. Micrometer Observation

Micrometer Observation is an application-level instrumentation API. An `Observation` models an operation and can be processed by multiple handlers:

- A metrics handler can record timers/counters.
- A tracing handler can create spans.
- A logging or custom handler can enrich metadata.

An `Observation` does not automatically create a span; that depends on the registry and registered handlers. With Spring Boot Actuator, many framework observations are auto-configured.

### 2.2. Micrometer Tracing

Micrometer Tracing provides a tracing abstraction bridging Observation to a tracer implementation. In Spring Boot, Observations emit spans through a tracing handler. Never assume simply adding a Micrometer Tracing dependency instruments every library; inspect auto-configuration and active instrumentations.

### 2.3. OpenTelemetry API and SDK

The OpenTelemetry API creates spans, context, and propagation. The SDK provides the tracer provider, samplers, processors, and exporters. A library may depend on the OTel API while the application still needs an SDK or bridge configured so spans are actually recorded and exported.

If an app already uses Micrometer Tracing with the OpenTelemetry bridge, initializing a second standalone OpenTelemetry SDK can create two tracer providers, two context managers, or two exporters—splitting traces or exporting spans twice.

### 2.4. OpenTelemetry Java Agent

The Java agent automatically instruments many libraries via bytecode manipulation. It emits spans without modifying application code and can also configure exporters, propagators, resource attributes, and samplers.

The agent does not automatically understand every business operation in your app. It excels at library boundaries like servlets, HTTP clients, JDBC, and messaging. Business spans such as `app.ai.answer`, `app.rag.retrieve`, or `app.ai.evaluation.case` may still need to be created via Observation or compatible APIs.

### 2.5. Library-internal instrumentation

Spring AI, Spring Framework, HTTP clients, or database libraries may emit their own Observations or spans. Some integrations go through Micrometer; others use OTel instrumentation or the agent. Exact behavior depends on library versions and configuration.

Never assume a library is instrumented merely because tracing dependencies exist. Run a representative request and inspect the actual instrumentation scopes and spans.

### 2.6. Responsibility table

| Component | Primary role | Can emit spans? | Can emit metrics? |
|---|---|---:|---:|
| Micrometer Observation | Business/framework observation API | Via tracing handler | Via metrics handler |
| Micrometer Tracing bridge | Connects Observation to a tracer | Yes | Not primary role |
| OpenTelemetry API | API for creating spans/context | Via SDK/provider | Via metrics API |
| OpenTelemetry SDK | Records, samples, processes, and exports | Yes | Yes |
| OpenTelemetry Java Agent | Runtime auto-instrumentation | Yes | Depends on instrumentation/config |
| Spring AI/framework instrumentation | Observes AI/framework operations | Possibly | Possibly |
| HTTP/JDBC library instrumentation | Observes transport/database operations | Possibly | Possibly |
| Manual instrumentation | Custom business boundaries | Possibly | Via Observation/metrics API |

Roles can overlap. Inspect runtime configuration, not only the dependency tree.

## 3. Assign one owner per operation boundary

The practical rule is **one primary instrumentation owner per operation boundary**. Nested spans remain valid whenever they measure distinct operations.

### 3.1. Suggested ownership matrix

| Boundary | Preferred owner | Optional complementary span | Avoid |
|---|---|---|---|
| HTTP server request | Spring Boot/Micrometer or Java agent | Business span for answer operation | Two server spans for the same request |
| HTTP client request | Java agent or Micrometer HTTP observation | Logical provider/model span | Two client spans for the same outbound call |
| JDBC query | Agent JDBC instrumentation or datasource instrumentation | Business retrieval span | Two DB client spans for the same SQL execution |
| Spring AI ChatClient | Spring AI/Micrometer observation if emitted by version | Business answer span | Adding a duplicate wrapper around the same ChatClient call |
| GenAI provider call | Spring AI/provider instrumentation or one OTel GenAI instrumentation | HTTP client span for transport | Two logical GenAI spans for one invocation |
| RAG retrieval | Custom Observation at business boundary | Vector DB/HTTP child spans | Multiple retrieval spans measuring the exact same pipeline |
| Tool execution | Custom Observation around tool callback | HTTP/DB spans inside tool | Recording tool execution when callback never ran |
| Evaluation case | Custom Observation/job instrumentation | Judge model span and persistence span | Letting trace sampling decide whether evaluator runs |

This is a starting point, not a rigid setup for every release. Final ownership must reflect actual spans emitted by your application.

### 3.2. Distinguish logical spans from transport spans

A single model call can legitimately produce two spans:

```text
app.ai.model.generate                 [logical model invocation]
└── CLIENT POST /v1/chat/completions   [one HTTP request]
```

The parent span can carry prompt version, provider, model alias, token usage, and final model outcome. The child span carries HTTP method/route/status and transport duration. Neither is duplicate because their scopes differ.

Conversely, if two client spans both measure the same POST request with identical start/end times and route/status, one instrumentation must be disabled or adjusted.

### 3.3. Business spans are not default wrappers for every method

Custom spans add value when establishing meaningful boundaries:

- The entire answer pipeline.
- A retrieval stage spanning rewrite, search, and merge.
- Tool dispatch/execution.
- Evaluation runs/cases.
- Workflows with retries, fallbacks, or parallel branches.

You do not need custom spans on every service method. If a method merely forwards to an already-instrumented library call without adding semantics, a wrapper span deepens the tree without adding insight.

## 4. Identifying duplicate spans in traces

### 4.1. Comparing identifying fields

When two spans look redundant, inspect:

| Field | Signal to check |
|---|---|
| Trace ID | Do they belong to the same trace? |
| Span ID | Two distinct spans, or the exact same span exported twice? |
| Parent span ID | Sharing a parent often indicates sibling instrumentation of one boundary |
| Span kind | Are SERVER/CLIENT/INTERNAL accurate? |
| Start/end timestamps | Do both spans cover nearly identical intervals? |
| Attributes | Are method, route, DB system, and statement operation identical? |
| Instrumentation scope | Which library name/version emitted each span? |
| Resource | Do service name/version match? |

Two records sharing the same Span ID appearing twice in the backend typically indicate export/ingestion duplication. Two different Span IDs with matching timestamps and attributes typically indicate two instrumentations emitting spans for the same boundary.

### 4.2. Instrumentation scope is key evidence

OpenTelemetry spans normally carry an instrumentation scope (name and potentially version of the instrumentation library). For example:

```text
instrumentation scope:
  io.micrometer.observation
  io.opentelemetry.javaagent.apache-httpclient
  io.opentelemetry.jdbc
  org.springframework.ai
```

Exact scope names vary by agent/library version. Use scope to identify which layer emitted a span rather than guessing from span names alone.

### 4.3. Duplicate server spans

An inbound request might produce:

- A server span from Spring Boot/Micrometer.
- A server span from the Java agent's servlet/Spring Web instrumentation.
- A custom controller span created by the app.

If all three measure the same request, pick one owner for the server boundary. Keep a business span if it models a distinct operation like `app.ai.answer`, but never wrap a controller merely to mirror HTTP method/route/status.

### 4.4. Duplicate client spans

Inspect when:

- Spring HTTP client observations are enabled while the Java agent instruments the same client library.
- A `RestClient`/`WebClient` wrapper emits a span while the agent instruments underlying Apache HttpClient/Netty.
- A provider SDK emits a client span while the agent instruments the underlying HTTP transport.

One logical GenAI span plus one HTTP client span can be completely valid. Two HTTP client spans for the same socket request usually are not.

### 4.5. Duplicate JDBC spans

Possible sources include:

- OpenTelemetry Java agent JDBC instrumentation.
- Datasource proxies/p6spy or tracing datasource decorators.
- Micrometer/ORM instrumentation emitting query spans.
- Custom spans around repository methods.

A business span `app.rag.vector.search` wrapping one DB span is valid. Two DB spans representing a single SQL execution require cleanup.

### 4.6. Unexpected span count jumps

Track spans per logical request by route/feature. If enabling the agent jumps span count from 8 to 18 with no business change, check:

- Two instrumentations covering the same boundary.
- Agent instrumenting both client wrapper and underlying transport.
- Retry instrumentation emitting attempt spans at both SDK and app layers.
- Spring AI and custom code both emitting a model invocation span.
- Async instrumentation emitting separate spans for submission and execution without distinguishing them.

Do not enforce one universal span count across all apps; establish baselines per operation and version.

## 5. Duplicate metrics and double counting

Duplicate instrumentation can double-count metrics even when the trace tree looks clean.

### 5.1. Two timers for the same request

For example:

- Spring Boot Observation records a server request timer.
- An agent or custom filter records another timer on the same endpoint.
- Dashboards sum both metrics across differing names or tags.

Request volume and latency become skewed. One metric for server requests and one for business answer operations can coexist if named and scoped distinctly—just never sum them as two requests.

### 5.2. Metrics recorded at both logical operation and attempt levels

For retries:

- `model.logical.calls` counts once per logical invocation.
- `model.http.attempts` counts every outbound request.
- `model.failures` can count per-attempt failures.
- `model.logical.failures` counts only operations whose final outcome failed.

These are distinct metrics, not duplicates. Name and document semantics clearly so dashboards never add them together mistakenly.

### 5.3. Never derive metrics from sampled traces

Metrics must stay independent of trace sampling. If a metrics handler only fires when a span is sampled, request counters and latency histograms under-report real traffic. Micrometer Observation can run multiple handlers; verify the metrics handler receives all observations as configured even when the tracing sampler drops spans.

### 5.4. Checking metric identity

To spot duplicates:

- Compare metric names, units, types, and tag keys.
- Compare `service.name`, `service.instance.id`, environment, and version.
- Check how many times one real request increments a counter.
- Check whether scrape/export pipelines pull from the same registry via two paths.
- Check whether Prometheus scrapes the same endpoint twice or a collector receives duplicate OTLP metrics.

Two differently named metrics with identical semantics can still cause dashboard double-counting. Standardize a metric catalog with explicit owners.

## 6. Context propagation and multiple TracerProviders

Conflicting instrumentation sometimes creates **two disconnected traces** for one request rather than duplicate spans.

### 6.1. Two independent SDKs in the same process

A misconfiguration occurs when:

- Spring Boot uses Micrometer Tracing with the OpenTelemetry bridge.
- Application code initializes another OpenTelemetry SDK and exporter.
- A Java agent also registers a global OpenTelemetry instance.
- One library pulls the global tracer while another pulls Micrometer's bridged tracer.

Spans may then:

- Carry different trace IDs despite serving the same request.
- Lack expected parent-child links.
- Export through two separate pipelines.
- Carry differing resource attributes or samplers.

Never initialize a second SDK/provider just to add a custom span. Use the application's configured tracing abstraction, or establish one clear SDK owner and compatible bridge.

### 6.2. Context propagation over HTTP

In distributed tracing, the calling service injects trace context into a carrier and the receiving service extracts it. With W3C Trace Context, standard headers are `traceparent` and optionally `tracestate`.

Verify:

- Consistent propagators across Spring Boot, OTel SDK/agent, and downstream services.
- HTTP client instrumentation injects one consistent context.
- Proxies/gateways do not accidentally strip or overwrite tracing headers.
- Nothing creates a fresh trace ID midway through an active request.
- Trace headers are never trusted as authentication, authorization, or tenant selection.

### 6.3. Context propagation across executors and Reactor

Async execution can drop context or restore stale context:

- A child span becomes a detached root because ThreadLocal/context failed to propagate.
- A task inherits stale context because ThreadLocal was not cleared.
- Two instrumentations wrap the same executor and emit duplicate spans.
- Reactor context and ThreadLocal are bridged twice, yielding unexpected parents.

Pick one context propagation mechanism compatible with your Spring Boot/Micrometer/agent versions. Inspect real traces across thread hops, `publishOn`, `subscribeOn`, `@Async`, and executor submissions.

### 6.4. Parent-child vs. span links

Never fabricate parent-child links merely to tie independent operations together. When an answer request finishes and an evaluation worker runs later, give the worker its own trace with a span link to the answer context. Use links/correlations instead of holding HTTP spans open over long background jobs.

## 7. Combining Spring Boot, Spring AI, and a Java agent

No single configuration fits every app. Choose one deployment model below and verify with real traces.

### 7.1. Model A: Spring Boot/Micrometer as tracing owner

Fits when the application already uses Spring Boot Actuator, Micrometer Observation, and Micrometer Tracing:

```text
Spring MVC/WebFlux observations
Spring AI observations
Manual business observations
          |
          v
Micrometer ObservationRegistry
          |
          v
Micrometer Tracing bridge
          |
          v
Tracer implementation + exporter
          |
          v
Collector / backend
```

In this model:

- Use `Observation` for business spans.
- Rely on built-in framework observations for HTTP/server/client where supported.
- Add selective auto-instrumentation only for unobserved boundaries.
- Avoid creating a separate standalone SDK/provider.

### 7.2. Model B: OpenTelemetry Java agent as auto-instrumentation owner

Fits when you want the agent to instrument servlets, HTTP clients, JDBC, messaging, and supported libraries:

```text
Application code
  ├── Spring AI / framework observations
  └── Manual business spans
          |
          v
Micrometer/OTel API bridge (if used)
          |
          v
OpenTelemetry Java Agent SDK/provider
  ├── servlet instrumentation
  ├── HTTP client instrumentation
  ├── JDBC instrumentation
  └── messaging/executor instrumentation
          |
          v
OTLP exporter -> Collector -> backend
```

In this model:

- The agent owns the library boundaries it instruments.
- Business code emits spans through APIs compatible with the agent/global provider or configured Micrometer bridge.
- Do not initialize a second exporter/SDK in the app when the agent owns the pipeline.
- Disable specific agent instrumentations only where framework/library instrumentation already owns that boundary.

### 7.3. Model C: Controlled hybrid

A hybrid approach can work well:

- Spring Boot/Micrometer creates server observations.
- The Java agent instruments JDBC or an otherwise uninstrumented HTTP client.
- Spring AI emits logical model observations.
- Custom code emits business spans for RAG/tools/evaluation.

This requires an explicit ownership map and tests confirming zero duplication. Hybrid never means turning everything on simultaneously.

## 8. Disabling or scoping overlapping instrumentation

Once you confirm two instrumentations cover the same boundary, disable only the redundant one. Avoid turning off all tracing just because one span type is duplicated.

### 8.1. OpenTelemetry Java Agent per-instrumentation controls

The Java agent lets you toggle individual instrumentations by name. Configuration typically looks like:

```bash
OTEL_INSTRUMENTATION_SERVLET_ENABLED=false
OTEL_INSTRUMENTATION_JDBC_ENABLED=true
OTEL_INSTRUMENTATION_APACHE_HTTPCLIENT_ENABLED=true
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

Supported instrumentation names and exact variable names depend on the agent version and libraries. Check the configuration reference for your exact agent artifact/version; never copy example names your agent does not recognize.

Equivalent properties like `otel.instrumentation.<name>.enabled` can be used in agent config. If disabling by default and selectively enabling, check `otel.instrumentation.common.default-enabled` and supported exceptions in your specific version.

### 8.2. Where should you disable?

| Scenario | Approach |
|---|---|
| Spring Boot server observation and agent server span overlap | Pick one server owner; disable the agent instrumentation or specific Observation after verifying |
| HTTP client observation and agent client span overlap | Pick one client instrumentation; keep logical model spans if meaningful |
| JDBC agent span and datasource proxy span overlap | Keep one DB instrumentation |
| Spring AI emits model observation overlapping custom model wrapper | Remove custom wrapper or keep only business-level answer span |
| Two exporters ship the same SDK spans | Configure a single export path or partition signals explicitly |
| Metrics timer double-recorded | Disable one metrics handler/filter or distinguish metric names/semantics |

### 8.3. Spring Boot Observation controls

Spring Boot can enable/disable observations by name via `management.observations.enable.*` in supported versions. Exact observation names and behavior depend on Spring Boot/framework versions.

Before disabling:

1. Identify the exact observation name from the registry/trace.
2. Check whether that observation emits metrics, spans, or both.
3. Verify disabling it will not drop a metric timer used by dashboards.
4. To suppress only tracing while keeping metrics, consider an `ObservationPredicate`/handler filter instead of disabling the entire observation.

### 8.4. Do not disable propagation along with instrumentation

Turning off an auto-instrumented span does not necessarily mean disabling context propagation. An HTTP client may still need to inject trace context so downstream spans attach to the parent. Inspect separately:

- Span creation.
- Context extraction/injection.
- Metrics instrumentation.
- Exporter pipeline.

Never disable propagation globally merely to eliminate duplicate spans.

## 9. Applying to Spring AI: answer, model, RAG, and tools

Spring AI involves multiple operation layers:

- Logical `ChatClient`/`ChatModel` interaction.
- Provider HTTP requests.
- Advisor chains.
- Retrieval and vector store calls.
- Tool dispatch and callback execution.
- Evaluation/judge orchestration.

A helpful trace contains several of these layers, each with distinct semantics.

### 9.1. Reference trace tree

```text
SERVER POST /api/answers                [one server instrumentation]
└── app.ai.answer                       [business operation]
    ├── Spring AI ChatClient operation  [framework observation, if present]
    │   ├── app.rag.retrieve            [custom business boundary, if missing]
    │   │   └── CLIENT/DB search        [one library instrumentation]
    │   └── app.ai.model.generate       [logical model call, if not already emitted]
    │       └── CLIENT POST /chat       [one HTTP client instrumentation]
    └── app.ai.tool.execute             [custom callback boundary]
        └── CLIENT GET /orders/{id}     [one HTTP client instrumentation]
```

This is a reference structure, not a mandate to create every span manually. Where your current Spring AI version already emits `ChatClient`/model/retrieval observations, use them and add only missing business boundaries.

### 9.2. ChatClient and ChatModel

Before wrapping `chatClient.prompt().call()` in a custom span:

1. Check whether your Spring AI version provides Observation instrumentation for `ChatClient`/`ChatModel`.
2. Enable tracing in a test environment and inspect the span tree.
3. Identify which observation represents `ChatClient` and which represents the provider/model invocation.
4. Add `app.ai.answer` only if you need a business boundary covering retrieval, tool loops, answer assembly, or steps outside `ChatClient`.
5. Never add `app.ai.model.generate` if an equivalent span already exists.

Observation names, attributes, and instrumentation depth vary across Spring AI releases. Rely on runtime instrumentation scopes and traces rather than hardcoding assumptions from this guide.

### 9.3. RAG and VectorStore

A RAG pipeline can include query rewrite, embedding, vector search, rerank, context assembly, and generation. You can instrument:

- `app.rag.retrieve`: logical retrieval stage.
- `app.rag.vector.search`: one vector store query if no suitable span exists yet.
- HTTP/JDBC client spans: real transport/database calls.

If the `VectorStore` implementation calls the embedding model itself with its own instrumentation, never add a fake embedding span or invoke embedding a second time just to measure it. Attach topK, index version, hit count, and filter policy on the owning operation; never log raw queries or document contents.

### 9.4. Tool calling

Tool dispatch and tool execution are distinct operations:

- Dispatch validates tool name, schema, and permissions.
- Execution runs the actual callback.
- HTTP/DB spans inside the callback measure downstream calls.

If Spring AI instrumentation already emits a span for the tool callback, do not wrap an identical span around it. Add a business span only to record policy decisions, idempotency outcomes, or normalized tool results.

Never emit an HTTP client span when policy blocked the tool before sending any request.

### 9.5. Evaluation workers

Evaluation workers can use separate traces with spans for cases, judge model calls, and persistence. When an async job links to an answer trace:

- The link expresses the relationship between two independent traces.
- Worker traces have their own sampling policy.
- The result store holds run/case/`answerTraceId`/`judgeTraceId` and verdicts.
- Never wrap already-instrumented model/judge calls in redundant spans.

## 10. Example custom Observation without duplicating framework spans

Custom `Observation`s should establish business boundaries frameworks do not provide. For instance, `app.ai.answer` wraps application orchestration while `ChatClient`, HTTP client, and database observations continue coming from their respective owners.

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
final class AnswerOrchestrator {
    private final ObservationRegistry observations;
    private final ExistingAnswerPipeline pipeline;

    AnswerOrchestrator(
            ObservationRegistry observations,
            ExistingAnswerPipeline pipeline) {
        this.observations = observations;
        this.pipeline = pipeline;
    }

    Answer answer(AnswerRequest request) {
        Observation observation = Observation.createNotStarted(
                        "app.ai.answer", observations)
                .lowCardinalityKeyValue(
                        "app.ai.feature", "policy_assistant")
                .lowCardinalityKeyValue(
                        "app.ai.mode", request.mode())
                .lowCardinalityKeyValue(
                        "app.ai.operation", "answer");

        return observation.observe(() -> pipeline.execute(request));
    }
}
```

`ExistingAnswerPipeline` represents the application's orchestration service here. The custom span wraps only the business operation; the pipeline keeps using Spring AI's built-in observations and client instrumentation. Avoid wrapping every inner helper method that already emits appropriate spans.

### 10.1. Add custom spans only when a boundary is missing

If traces show only an HTTP span and a model span, yet you need to know how long the RAG stage took, add an `app.rag.retrieve` Observation around retrieval orchestration. Do not add extra spans around underlying HTTP/DB calls that are already instrumented.

### 10.2. Never create two ObservationRegistry instances

Inject the Spring Boot-managed registry into services. Avoid calling `ObservationRegistry.create()` inside services/beans to create isolated registries, as their handlers and tracing contexts will diverge from the main registry.

### 10.3. Never instantiate a new SDK inside a custom span helper

Custom instrumentation must not instantiate a new `OpenTelemetrySdk`, `SdkTracerProvider`, `BatchSpanProcessor`, or OTLP exporter when the app or agent already owns the pipeline. Use the existing API/bridge and verify spans land in the right trace.

## 11. Duplicate exporters and telemetry pipelines

A single span can be exported twice even if created once:

```text
One TracerProvider
      |
      +---- OTLP exporter -> Collector
      |
      +---- OTLP exporter -> Backend

Collector
      |
      +---- exporter -> Backend
```

If one SDK exports directly to the backend and simultaneously ships through a collector, the backend receives duplicates or inconsistently configured data. Not every exporter fan-out is wrong; trouble occurs when the same signal reaches the same backend via two paths without deduplication or partitioning.

### 11.1. Choose a single export path

Common topology:

```text
Application / Java Agent
          |
          | OTLP
          v
OpenTelemetry Collector
          |
          +--> trace backend
          +--> metrics backend (if configured by pipeline)
```

If you must export directly from the process to another backend, document the exact signal, endpoint, resource, and purpose so identical spans are never sent twice.

### 11.2. Distinguish duplicate spans from duplicate ingestion

- Same Span ID appearing twice: check exporter retries, collector routing, backend ingestion, and fan-out.
- Two distinct Span IDs with identical operation/timestamps: check for two instrumentations.
- Two traces with different trace IDs for one request: check SDKs/providers/context propagation.
- One trace having parent and child for the same operation: check wrappers/auto-instrumentation and span ownership.

### 11.3. Exporter retries are not business operation retries

Exporters may retry sending batches when collectors/backends are unreachable. Those are telemetry delivery retries, not model/tool operation retries. Monitor exporter queues, send failures, dropped spans, and collector receive counts separately; never mix exporter attempts into model call metrics.

## 12. Workflow for investigating duplicate instrumentation

When a trace shows redundant spans, never randomly turn off dependencies. Follow a repeatable process to find the true owner.

### Step 1: Capture a baseline before changing anything

Run a representative request in dev/staging and save:

- The full trace.
- Span count per trace.
- Each span's name, kind, parent ID, start/end, and instrumentation scope.
- Resource attributes.
- Related metric samples.
- Request counts at the server, mock provider, or test database fixture.

Use a reproducible request for before/after comparisons. Avoid toggling multiple instrumentations at once, which obscures which change caused the effect.

### Step 2: Map spans by boundary

| Boundary | Current span | Instrumentation scope | Duplicate? | Desired owner |
|---|---|---|---|---|
| HTTP server | SERVER /api/answers | Micrometer | Possible | Pick one |
| HTTP server | SERVER /api/answers | Java agent | Possible | Pick one |
| Answer business | app.ai.answer | Application | No if distinct | Application |
| Model logical call | GenAI/chat span | Spring AI | No if distinct | Spring AI |
| Provider HTTP | CLIENT /chat | Java agent | Check | Agent or Micrometer |
| Vector DB | DB query span | JDBC agent | Check | Agent or datasource |

This is a worksheet template, not a prediction of default spans. Fill in actual scopes and names from your app's traces.

### Step 3: Verify real operations

Count real HTTP calls via a mock server, access logs, or a provider stub's request counter. If the trace shows two client spans while the server saw one request, duplicate instrumentation is likely. If the server saw two requests, retries or real duplicate calls occurred—never silence a span before verifying.

### Step 4: Choose the owner and change one configuration

Assign each boundary to:

- Framework/Micrometer.
- Java agent.
- Library instrumentation.
- Manual business instrumentation.

Then adjust only the redundant instrumentation while preserving context propagation and all other required spans.

### Step 5: Compare traces and metrics after the change

Verify:

- Span count dropped by exactly the duplicate portion.
- Parent/child links remain valid.
- Downstream traces still connect to upstream.
- Actual HTTP/DB request counts did not change unexpectedly.
- Request/error/latency metrics remain intact.
- Token, cost, and evaluation records remain complete.
- No detached traces or unexpected root spans appeared.

## 13. Environment-specific configuration and controls

Instrumentation should be configured clearly per environment and adjustable without altering business logic.

### 13.1. Example environment-level agent options

A staging config might keep server spans from Spring Boot while letting the agent instrument JDBC/HTTP clients:

```bash
OTEL_INSTRUMENTATION_SERVLET_ENABLED=false
OTEL_INSTRUMENTATION_JDBC_ENABLED=true
OTEL_INSTRUMENTATION_APACHE_HTTPCLIENT_ENABLED=true
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

This only illustrates selective instrumentation. Agent versions, framework stacks, and instrumentation names determine valid variables. WebFlux, Jetty, Tomcat, or different HTTP clients use different names. Check startup logs/config diagnostics to confirm the agent picked up options.

### 13.2. Spring Boot configuration

Spring Boot can toggle observations by name in supported versions:

```yaml
management:
  observations:
    enable:
      http.server.requests: true
```

Example names are illustrative; use exact observation names for your Spring Boot/framework version. Before disabling an observation to remove a duplicate span, verify it is not also feeding a dashboard metric timer.

### 13.3. Never disable all instrumentation by default in production

Disabling the entire agent eliminates HTTP/JDBC/messaging visibility and hampers investigations. Changes should specify:

- Exact scope (service, library, operation).
- Reason and evidence of duplication.
- Team approval owner.
- Before/after validation.
- Rollback configuration.

### 13.4. Resource attributes and service identity

When both Micrometer and the Java agent export, they must share a consistent service identity:

- `service.name`
- `service.version`
- `deployment.environment.name`
- Service namespace/instance identity if needed

If the same process exports spans under different resource identities, backends display two separate services or split trace searches. Never assign different values to the same resource attribute across two pipelines for the same service instance.

## 14. Testing to prevent duplicate instrumentation from returning

Instrumentation configuration is part of your operational contract. Maintain controlled smoke/integration tests to catch duplicates after upgrading Spring Boot, Spring AI, agents, or HTTP clients.

### 14.1. Test a reproducible request

Build a test endpoint that:

1. Receives an HTTP request.
2. Calls a fake/stub `ChatClient`.
3. Calls a fake vector store or test database.
4. Executes a tool callback.
5. Returns a response.

Collect spans via a test exporter/collector or test backend. Assert each boundary emits only the expected number of spans.

### 14.2. Span tree contract

Reference assertions:

```text
one SERVER span for the inbound HTTP request
one app.ai.answer business span
one logical model span if the framework emits it
one CLIENT span for each actual outbound HTTP request
one DB span for each actual database operation
one tool execution span for each callback execution
all children have the expected parent/trace context
```

Do not hardcode a brittle total span count if framework versions add meaningful spans. Assert by operation boundary and instrumentation owner instead of fragile exact snapshots.

### 14.3. Duplicate detection checks

You can define heuristics for same-boundary candidates:

- Same trace.
- Same span kind.
- Same normalized route/DB operation.
- Same parent or a parent relationship lacking business meaning.
- Near-complete time overlap.
- Two different instrumentation scopes.

Heuristics flag candidates for review rather than auto-deleting spans. A logical span validly wraps a transport span even though their durations overlap.

### 14.4. Testing metrics

For a single request:

- Server request counter increments by exactly one.
- Business answer counter increments by exactly one.
- Outbound HTTP attempt counter increments by actual outbound requests.
- DB operation counter increments by actual SQL executions.
- Trace sampling never alters metric counts.

Do not merge business answer counts with HTTP server request counts when their semantics differ.

### 14.5. Testing propagation

Send a request across two test services and verify:

- Downstream trace ID equals upstream trace ID.
- Downstream parent span ID points to the matching client/server boundary per propagator.
- No unintended new root trace spawns.
- Async children keep accurate context or use span links when lifecycles are independent.
- Disabling one span instrumentation does not break required propagation.

## 15. Upgrading libraries and Java agents safely

Upgrades can introduce new instrumentation or rename spans/attributes. For example, a framework release may begin emitting Observations where only the Java agent previously emitted spans, introducing duplicates right after upgrading.

### 15.1. Upgrade workflow

1. Record Spring Boot, Spring AI, Micrometer, OTel SDK/bridge, Java agent, and HTTP/JDBC client versions.
2. Save baseline traces for representative operations.
3. Read release notes and configuration options for relevant instrumentations.
4. Upgrade in staging using reproducible traffic/test cases.
5. Compare span trees, instrumentation scopes, attributes, and metrics.
6. Adjust owners/configurations where new instrumentation creates overlaps.
7. Run smoke tests before rolling out to production.

### 15.2. Version pinning and configuration drift

Never let the agent version float outside dependency/runtime manifests. Track:

- Agent artifact/version.
- Application dependency versions.
- Instrumentation enable/disable flags.
- Exporter endpoint and protocol.
- Samplers/propagators.
- Resource attributes.

Keep these in deployment manifests or config/secrets management; never store credentials/tokens in docs or traces.

### 15.3. Post-upgrade canary

Roll out to a small canary group first:

- Compare spans per request.
- Check duplicate candidates.
- Compare HTTP/DB request counts.
- Compare trace completeness and error rates.
- Check metric cardinality and exporter drops.

Proceed to broad rollout only once visibility holds steady with zero double counting.

## 16. Diagnosing by symptom

| Symptom | Likely cause | How to verify |
|---|---|---|
| Two SERVER spans with same route and duration | Spring Boot + agent both instrument server | Check instrumentation scopes, parent IDs, and one test request |
| Two CLIENT spans for same HTTP route | Micrometer/client library + agent | Check Span IDs, timestamps, and mock server request count |
| Two DB spans for same SQL operation | JDBC agent + datasource proxy/ORM instrumentation | Check scopes and real SQL execution count |
| Two trace IDs in one request | Two TracerProviders/context managers or lost context | Inspect active span, propagator, and exporter/provider config |
| Same Span ID appears twice in backend | Exporter fan-out, collector routing, or ingestion duplicate | Inspect raw OTLP/export path and collector pipeline |
| Span count jumps after upgrade | New framework observations or changed agent instrumentation | Compare versions/scopes before and after |
| Metrics double while spans stay unchanged | Two metrics handlers/filters or duplicate scraping | Inspect registry, scrape targets, and metric identity |
| Metrics drop after disabling observation | Observation fed both metrics and tracing handlers | Inspect handler chain; filter tracing only if needed |
| Downstream spans lost after disabling agent | Disabled propagation or client instrumentation owning inject/extract | Check trace headers and downstream context |
| Business span and HTTP span overlap | Likely valid logical operation + transport call | Verify distinct semantics and attributes |
| Trace splits into multiple roots on async | Context propagation broken | Inspect executor/Reactor context and parent IDs |
| Provider saw two requests while trace shows one client span | An uninstrumented retry layer | Cross-check provider stub/access logs with retry metrics |

### 16.1. Agent diagnostic logs

In staging, enable agent diagnostic logging per your version's docs to inspect:

- Agent version and loaded instrumentation modules.
- Which instrumentations are enabled/disabled.
- Which config options were recognized.
- Active exporters and propagators.
- Warnings on class transformation or exporter initialization.

Do not leave verbose agent debug logging on long-term in production if it adds overhead or logs sensitive data.

### 16.2. Never "fix" duplicates by renaming spans

Renaming one span from `HTTP POST` to `custom-http` does not remove duplicate instrumentation—it merely hides the similarity. Fix the boundary, owner, and configuration emitting the span.

## 17. Security and telemetry data quality

Combining multiple instrumentations can bloat attributes unexpectedly. Agents may automatically attach URLs, DB metadata, or exception details; custom code may attach prompt/model/evaluation fields.

### 17.1. Allowlist attributes

Export only metadata needed for diagnostics:

- Operation names/route templates.
- Normalized provider/model aliases.
- Prompt/pipeline/index/rubric versions.
- Retry attempts/outcomes and latencies.
- Allowlisted tool names.
- Token usage and cost per policy.

Avoid:

- Raw prompts, answers, or conversation transcripts.
- Authorization headers, API keys, cookies.
- SQL bind values and raw query parameters.
- Tool arguments containing account/order/customer data.
- User IDs or document IDs without clear purpose and policy.

### 17.2. Redact across every instrumentation source

Apply redaction across:

- Manual Observation attributes/events.
- Spring/framework instrumentation.
- Java agent instrumentation.
- HTTP/JDBC instrumentation.
- Logs and exporter processors.

Redacting only custom spans is insufficient if the agent still exports headers, SQL statements, or exception messages. Inspect payloads after the collector, not only UI-masked views.

### 17.3. Cardinality and span size

When two instrumentations write attributes, spans can bloat. Maintain:

- Stable span names.
- Properly typed, namespaced attributes.
- Low-cardinality metric dimensions.
- High-cardinality identifiers only in traces/result stores when allowed.
- No large serialized objects or document content on spans.

## 18. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Enabling every instrumentation at once unchecked | Duplicate spans and metrics | Build an ownership map and baseline |
| Assuming two same-named spans are always duplicates | Deleting distinct logical/transport spans | Check semantics, scope, and boundary |
| Assuming all parent-child overlap is wrong | Losing valid business spans | Distinguish logical operations from I/O |
| Creating a second OTel SDK alongside bridge/agent | Split traces and duplicate exports | Use one tracing provider/export path |
| Wrapping every method in custom spans | Deep, noisy traces | Instrument meaningful boundaries only |
| Wrapping `ChatClient` when Spring AI already observes it | Double-recorded model operations | Inspect traces before adding custom spans |
| Disabling the whole Java agent to fix one duplicate | Losing JDBC/HTTP visibility | Disable only the specific instrumentation module |
| Disabling Observation to drop a span without checking metrics | Dashboards lose timers/counters | Filter tracing handler or use a predicate |
| Disabling context propagation alongside auto-instrumentation | Downstream traces detach | Manage span creation and propagation separately |
| Exporting both directly and via collector to same backend | Duplicate ingestion | Pick a single export path |
| Not verifying whether agent config took effect | Thinking modules are disabled while spans persist | Check startup diagnostics and trace scopes |
| Skipping tests after upgrades | Duplicates return as frameworks add instrumentation | Smoke tests and canary rollouts |
| Renaming spans to hide duplicates | Underlying ownership issue remains | Fix the instrumentation source |
| Putting trace/case IDs in metric labels | Cardinality explosion | Aggregated metrics + detailed traces |
| Using trace counts as request counts | Wrong denominators from sampling/duplicates | Independent request metrics |

## 19. Hands-on exercise: consolidating instrumentation for a Spring AI service

**Context:** An answer API uses Spring Boot Actuator, Spring AI `ChatClient`, PGvector, and an order-lookup tool. The service runs with the OpenTelemetry Java Agent. Traces currently show two server spans, two HTTP client spans per model call, and request metrics nearly doubled after enabling the agent.

### Part A — Take inventory

1. Record versions of Spring Boot, Spring AI, Micrometer, tracing bridge, Java agent, HTTP client, and JDBC driver.
2. Capture a representative trace for an answer request.
3. Tabulate every span's name, kind, parent, scope, and resource.
4. Count actual outbound requests using a mock provider and DB fixture.
5. Identify which boundaries are owned by two instrumentations.

### Part B — Assign ownership

1. Choose one owner for the HTTP server boundary.
2. Choose one owner for model provider HTTP transport.
3. Keep the logical GenAI span if its semantics differ from the HTTP span.
4. Choose one JDBC instrumentation.
5. Keep business spans for answer/RAG/tool/evaluation where the framework lacks equivalent boundaries.

### Part C — Apply controlled configuration changes

1. Disable the overlapping agent instrumentation or Observation in staging.
2. Avoid creating a second SDK/provider.
3. Keep context propagation and the exporter path unified.
4. Verify resource/service identity matches across all spans.
5. Save the config diff and rollback plan.

### Part D — Test after changes

1. One inbound request produces one server span for the chosen boundary.
2. One outbound HTTP request produces one transport client span.
3. Logical model spans still appear if provided by the framework.
4. One SQL execution produces one DB span.
5. Downstream traces share the trace ID and proper parent links.
6. Request/latency metrics record exactly once.
7. Token usage, cost, and evaluation records remain unaffected.
8. Zero raw prompts/tool arguments/API keys appear in exported telemetry.

### Self-check questions

**1. Are a logical model span and an HTTP client span duplicates?**  
Not necessarily. The logical span measures the model invocation; the HTTP client span measures a single transport request. They can form a valid parent-child pair when each carries distinct semantics.

**2. Are two spans with the same name always duplicates?**  
No. Compare instrumentation scopes, IDs, parents, timing, span kinds, and operation semantics. Identical names can represent two valid attempts or two parallel branches.

**3. How does the same Span ID appearing twice differ from two different Span IDs with identical timing?**  
Same Span ID usually points to duplicate export/ingestion. Two distinct Span IDs usually point to two instrumentations emitting spans for one boundary.

**4. Should we disable the entire Java agent to remove duplicate server spans?**  
Not if only server instrumentation overlaps. Disable the specific instrumentation module and verify other HTTP/JDBC spans keep working.

**5. Why shouldn't a helper class create its own OTel SDK?**  
The application/agent likely already owns the `TracerProvider`, context manager, and exporter. A second SDK creates detached traces, mismatched resources, or duplicate exports.

**6. What else might break besides tracing if you disable an Observation?**  
An Observation can feed both a metrics handler and a tracing handler. Disabling it can drop timers/counters; check the handler chain or filter tracing separately.

**7. If disabling an agent instrumentation causes downstream traces to lose their parent, what should you check?**  
Check context injection/extraction and propagators. Span creation and propagation are related but distinct mechanisms.

## 20. Key takeaways

- **Duplicate instrumentation** happens when multiple layers emit telemetry for the same operation boundary; not all nested spans are duplicates.
- **Micrometer Observation** is the instrumentation API; **Micrometer Tracing** bridges Observation to a tracer; the **OTel SDK** records/processes/exports; the **Java agent** auto-instruments libraries.
- **Each operation boundary needs one primary owner**; logical/business spans and transport spans can still coexist when their semantics differ.
- **Instrumentation scope, Span ID, parent ID, span kind, timestamps, and attributes** reveal which layer produced each span.
- **Repeated identical Span IDs** suggest duplicate export/ingestion; two different Span IDs on one boundary suggest duplicate instrumentation.
- **Duplicate metrics** must be checked independently of duplicate spans; metrics for logical calls and dependency attempts validly capture different semantics.
- **Never initialize a second OTel SDK/provider/exporter** when an agent or Spring Boot bridge already owns the pipeline.
- **Disable instrumentation selectively** per library/boundary while preserving context propagation and needed metrics.
- **Spring AI** may emit observations for `ChatClient`/models/retrieval depending on version; inspect runtime traces before adding custom spans.
- **Keep the exporter pipeline unambiguous**; never ship identical spans to the same backend via two paths.
- **Test after upgrades** to catch newly introduced instrumentation and configuration drift.
- **Redaction and cardinality controls** must cover framework, agent, library, and manual instrumentation alike.

Avoiding duplicate instrumentation ensures Spring AI traces reflect true operation counts, accurate relationships, and clear telemetry origins. When every boundary has an explicit owner, logical model/RAG/tool spans stay distinct from HTTP/JDBC transport spans, exporters follow one unified path, and metrics are verified independently, engineering teams can trust latency, error, token/cost, and evaluation provenance across every prompt, model, and pipeline version.
