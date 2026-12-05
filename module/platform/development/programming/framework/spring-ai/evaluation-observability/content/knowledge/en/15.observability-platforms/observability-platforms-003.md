# ObservationRegistry, MeterRegistry, and Tracing Bridge in Spring AI Applications

When a Spring AI application responds slowly after a model change, the development team often asks: **How long did the request take? Which step was slow? Are traces linked to RAG retrieval and tool calls?** An `Observation` can describe the activity to measure, but does not by itself guarantee that duration will appear in Prometheus or that spans will reach a tracing backend. To design observability properly, you must understand the distinct roles of **`ObservationRegistry`**, **`MeterRegistry`**, and the **tracing bridge**.

This lesson belongs to the **Observability Platforms** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module aims to evaluate Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling tests, while using metrics, traces, cost, and latency to detect causes of regressions across prompt, model, and pipeline versions.

Core idea: **`ObservationRegistry` receives and coordinates the lifecycle; `MeterRegistry` manages measurements; the tracing bridge connects Micrometer Tracing to a concrete tracer.** All of them serve technical observation and do not by themselves confirm business task success or AI answer accuracy.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the roles of `Observation`, `ObservationRegistry`, `ObservationHandler`, `MeterRegistry`, `Tracer`, and the tracing bridge.
2. Distinguish **instrumenting an activity** from **persisting a metric** or **exporting a distributed trace**.
3. Configure metrics export via Prometheus and traces export via OpenTelemetry/OTLP in Spring Boot with compatible dependencies.
4. Write Java using the Observation API and `MeterRegistry` to measure custom RAG/evaluation steps without double-counting.
5. Use trace ID/span ID, parent context, low/high-cardinality attributes, and context propagation appropriately.
6. Separate technical errors, quality verdicts, and business statuses from tool outcomes.
7. Diagnose symptoms such as "metrics exist but no traces", "disconnected spans", and "p95 increased after prompt change".

## 2. Overall Architecture: One Observation, Multiple Export Paths

```mermaid
flowchart TD
    APP["Spring AI: RAG / ChatModel / tool / evaluator"] --> OB["Observation + ObservationRegistry"]
    OB --> MH["Meter ObservationHandler"]
    OB --> TH["Tracing ObservationHandler"]
    MH --> MR["MeterRegistry"]
    MR --> PROM["Metrics exporter / Prometheus"]
    TH --> TR["Micrometer Tracer"]
    TR --> BR["Tracing bridge: OTel or Brave"]
    BR --> EXP["Span exporter / collector"]
    EXP --> BACK["Tracing backend"]
```

The diagram depicts a **system with all required components configured**, not a promise that adding a single dependency makes every arrow work. In practice, you may have metrics only, traces only, both, or no export path yet.

| Component | Responsibility | What it is not |
|---|---|---|
| **`ObservationRegistry`** | Manages handlers, conventions, filters, and Observation lifecycle events. | Time-series store or tracing backend. |
| **`MeterRegistry`** | Registers counters, timers, gauges, distribution summaries; provides measurements to registries/exporters. | Manager of parent-child traces. |
| **`ObservationHandler`** | Converts `onStart/onStop/onError/...` into metric updates, spans, or custom processing. | Business rule validator. |
| **`Micrometer Tracer`** | API to create/access spans, scopes, and trace context via Micrometer Tracing. | Collector or trace visualization UI. |
| **Tracing bridge** | Adapter from Micrometer Tracing to an OTel/Brave implementation. | Exporter or source of truth for transactions. |
| **Exporter/Collector** | Transmits data to observability backends. | Model evaluator or business confirmation tool. |

### 2.1. Running Example

A user asks: "Has my order ORD-1042 been refunded yet?" The application:

1. Verifies permission to view the order.
2. Retrieves RAG policies, if needed.
3. Calls `lookupRefundStatus`.
4. Generates an answer with the model.
5. Checks whether the answer is consistent with the tool result.

Signals:

```text
Observation       app.ai.support.request
Child observation app.ai.rag.retrieval
Child observation app.ai.quality.tool_consistency
Meter             request duration, tool timeout count, verdict count
Span              request -> retrieval -> model -> tool -> evaluation
Verified outcome  refund.status = PENDING
```

If the tool returns `PENDING`, **never say "Refund completed"** merely because the tool call's trace succeeded at the technical layer.

## 3. ObservationRegistry: Coordinating the Observation Lifecycle

`ObservationRegistry` belongs to Micrometer Observation. An `Observation` represents a named activity with metadata and typically executes these operations:

```text
createNotStarted -> start -> openScope
                 -> event / error (if any)
                 -> closeScope -> stop
```

The registry can contain:

- **Observation handlers:** receive lifecycle callbacks and turn them into metrics, tracing, or custom behavior.
- **Observation conventions:** standardize names, contextual names, and low/high-cardinality key-values.
- **Observation predicates/filters:** determine which observations are processed and how context is modified by configuration.
- **Scope/current observation:** enables linking nested activities when appropriate integration is present.

**Note:** scope is not the entire lifecycle. `Scope.close()` restores the active context; `Observation.stop()` ends the activity and signals handlers to finish timers/spans.

### 3.1. Java Example Creating an Observation

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class RetrievalService {
    private final ObservationRegistry observations;

    public RetrievalService(ObservationRegistry observations) {
        this.observations = observations;
    }

    public String retrieve(String question) {
        return Observation
            .createNotStarted("app.ai.retrieval", observations)
            .lowCardinalityKeyValue("feature", "policy-qa")
            .observe(() -> authorizedSearch(question));
    }

    private String authorizedSearch(String question) {
        // Illustration: real implementation must authenticate and retrieve sources.
        return "Authorized context";
    }
}
```

`.observe(...)` handles starting, opening scope, running the lambda, reporting exceptions if thrown, and stopping the observation per the Micrometer API. It fits **synchronous** code. For streaming or async callbacks, measure according to the actual lifecycle rather than wrapping only publisher creation.

### 3.2. Having an Observation Without Signals

```java
ObservationRegistry registry = ObservationRegistry.create();

Observation.createNotStarted("app.ai.demo", registry)
    .observe(() -> doWork());
```

If this registry **has no metrics/tracing handlers**, the code still runs but produces no desired timers or spans. When using Spring Boot with auto-configuration, avoid creating an isolated registry and expecting metrics/traces to appear in the Boot-managed registries.

### 3.3. Choosing How to Instrument

| Situation | Implementation approach |
|---|---|
| Wrapping a synchronous operation with no custom milestones | `Observation.createNotStarted(...).observe(() -> work())`. |
| Needing intermediate events and scope control | Manage `start/openScope/event/error/stop` manually. |
| Needing standalone occurrence counts | `Counter` directly via `MeterRegistry`. |
| Needing timing and trace relationships | Observation with appropriate metrics + tracing handlers. |
| Asynchronous or streaming work | Instrument at actual start/completion points with propagation mechanisms. |

## 4. MeterRegistry: Managing Measurements and Time Series

`MeterRegistry` is the core API of Micrometer Metrics. It manages meter types:

| Meter | Meaning | Example in a Spring AI app |
|---|---|---|
| **Counter** | Cumulative increment count. | Tool timeouts or `FAIL` evaluation cases. |
| **Timer** | Execution count and duration of an operation. | Retrieval, model, and validator duration. |
| **DistributionSummary** | Distribution of non-duration values. | Chunks used or token count. |
| **Gauge** | Currently observed instantaneous value. | Pending jobs or queue depth. |
| **LongTaskTimer** | Elapsed time of long-running tasks while still active. | Long processing pipelines or async jobs. |

A meter is registered by **name and tag set**. A Prometheus, OTLP metrics, or other registry backend determines how data is exported. `MeterRegistry` **does not create distributed spans**.

### 4.1. Direct Counter and Timer Example

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;

public final class AiMetrics {
    private final MeterRegistry meters;

    public AiMetrics(MeterRegistry meters) {
        this.meters = meters;
    }

    public void recordToolTimeout(String registeredToolName) {
        // Tool names must belong to an application-defined bounded list.
        meters.counter("app.ai.tool.timeout",
                "tool", registeredToolName)
            .increment();
    }

    public void recordEvaluationDuration(long elapsedNanos) {
        Timer.builder("app.ai.evaluation.duration")
            .tag("criterion", "groundedness")
            .register(meters)
            .record(elapsedNanos, TimeUnit.NANOSECONDS);
    }
}
```

Direct measurement via the Meter API is useful for counters driven by structured outcomes or custom numbers. If an operation already has duration measured by an Observation + metrics handler, avoid manually recording a Timer **for the same semantics and tags**, which causes double-counting.

### 4.2. Counters Do Not Replace Evaluation Verdicts

The counter `app.ai.quality.cases{criterion="groundedness",verdict="fail"}` should only be incremented **after grading actually returns FAIL**. A cleanly completed `Observation` only proves the evaluator executed; it does not prove the answer passed quality checks.

```text
Technical execution: SUCCESS
Quality verdict:     FAIL
Business outcome:    UNKNOWN
```

Three different outcomes can coexist in a single request. Quality data must rest on rubrics/gold facts; business data must rest on an authoritative backend.

### 4.3. Controlling Cardinality

Metric tags must have a relatively small, stable set of values:

```text
criterion = relevance | groundedness | correctness
verdict   = pass | fail | needs_review | error
tool      = lookupOrder | cancelBooking | searchDocuments
feature   = policy-qa | order-support
```

Do not put `userId`, `traceId`, unique `caseId`, raw questions, transaction IDs, or full document URLs into metric tags. Every tag combination creates another time series, risking cardinality explosion, higher costs, and data exposure. Detailed IDs belong in **access-controlled logs/traces or evaluation stores**.

## 5. Metrics Handler: Connecting ObservationRegistry to MeterRegistry

```mermaid
flowchart LR
    O["Observation start / stop"] --> R["ObservationRegistry"]
    R --> H["Metrics ObservationHandler"]
    H --> M["MeterRegistry"]
    M --> E["Metrics backend"]
```

In Spring Boot Actuator, auto-configuration wires these metrics components when appropriate dependencies and properties are present. With standalone Micrometer, handlers can be registered manually.

### 5.1. Manual Configuration Example Producing Metrics Only

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

MeterRegistry meters = new SimpleMeterRegistry();
ObservationRegistry observations = ObservationRegistry.create();

observations.observationConfig().observationHandler(
    new DefaultMeterObservationHandler(meters)
);

Observation.createNotStarted("app.ai.retrieval", observations)
    .lowCardinalityKeyValue("feature", "policy-qa")
    .observe(() -> doVectorSearch());

long count = meters.get("app.ai.retrieval")
    .tag("feature", "policy-qa")
    .timer()
    .count();
```

The example assumes `doVectorSearch()` is an implemented method; `SimpleMeterRegistry` stores results in memory for demos/unit tests and **does not export Prometheus or OTLP**. This snippet has no tracing handler/bridge, so no traces are produced.

### 5.2. One Observation, Multiple Handlers

```text
Observation "app.ai.retrieval"
  -> metrics ObservationHandler -> Timer in MeterRegistry
  -> tracing ObservationHandler -> Span via Micrometer Tracer
  -> custom handler (if any) -> diagnostic event
```

Handlers are registered on `ObservationRegistry` and can filter which contexts they accept via `supportsContext`. If the registry has a handler that does not support the context, or the observation is filtered out, data still may not appear as expected.

## 6. Tracing Bridge: Micrometer Tracing to OpenTelemetry or Brave

Micrometer Tracing provides `Tracer`, `Span`, scope, and context propagation abstractions. A **Bridge** is an adapter to a concrete tracer implementation. Two common options are:

- **`micrometer-tracing-bridge-otel`:** uses OpenTelemetry.
- **`micrometer-tracing-bridge-brave`:** uses Brave.

In a typical configuration, choose **one consistent tracing path**. Do not add both bridges simultaneously just wanting "more traces" unless you have an explicit design for it.

```mermaid
flowchart TD
    OBS["ObservationRegistry"] --> HAND["Tracing ObservationHandler"]
    HAND --> API["Micrometer Tracer API"]
    API --> BR["OTel / Brave tracing bridge"]
    BR --> SDK["Tracer implementation + exporter"]
    SDK --> COL["Collector / receiver"]
    COL --> BACK["Tracing backend"]
```

**Distinguish:**

1. **Tracing ObservationHandler** receives Observation start/stop/scope events and creates/completes spans.
2. **Bridge** implements the Micrometer Tracing API using a specific tracer.
3. **Exporter/Collector** sends spans to the backend.

If any required piece is missing, you may have Observations and metrics while the trace dashboard remains empty.

### 6.1. TraceId, SpanId, and OperationId

| ID | Used for | Should it be a metric tag? |
|---|---|---|
| `traceId` | Viewing linked spans of a single request. | No, very high cardinality. |
| `spanId` | Distinguishing one step within a trace. | No. |
| `requestId` | Correlating HTTP/logs for a single request. | No. |
| `evaluationCaseId` | Cross-checking results of a regression case. | No; use evaluation store/logs. |
| `operationId` | Looking up final state of a business transaction. | No; must outlive traces. |
| `toolName` | Grouping a bounded set of tool calls. | Yes, if values are controlled. |

**TraceId does not replace operationId.** An asynchronous transaction may continue after the HTTP trace closes, or span multiple distinct traces.

### 6.2. Context Propagation Across HTTP and Queues

When an application calls microservices over HTTP, tracing typically requires propagation headers. With OpenTelemetry, W3C Trace Context (e.g., `traceparent`) is common. Propagation depends on **client/server instrumentation** and configuration; it does not happen automatically just by adding the bridge library.

```text
Chat API trace T
  -> tool orchestration span S1
     -> HTTP client span S2 + propagated context
        -> order service span S3 (same trace T if configured properly)
           -> database span S4
```

If the HTTP client is uninstrumented or headers do not reach the target service, S3 can become the root span of a separate trace.

### 6.3. Async/Reactive and Context Propagation

`Observation.Scope` is typically bound to the current execution context. Do not assume `ThreadLocal` automatically crosses `CompletableFuture`, executors, queues, or Reactor. You need compatible mechanisms such as Micrometer Context Propagation, Reactor Context, or runtime instrumentation. For async tasks that do not fit a parent-child model, **span links** may represent the relationship more accurately.

For **streaming ChatModel**, wrapping an Observation only around *creating* the `Flux` does not guarantee measuring until stream completion. Instrument from subscribe to terminal events, or use built-in instrumentation compatible with your Spring AI/Reactor version.

### 6.4. Sampling and Missing Traces

Traces can be sampled to reduce cost. A missing trace **does not prove a request did not happen**. Metric counters/timers should be measured appropriately across all traffic; if deriving rates from sampled traces, you must account for the sampling method and denominator.

## 7. Configuration with Spring Boot Actuator

In Spring Boot applications, the standard approach is letting **Actuator/auto-configuration** create beans, metrics handlers, tracers, and bridges from compatible dependencies and settings. The snippet below **illustrates the Spring Boot 3.x ecosystem**; starters/artifacts and properties may vary across Spring Boot/Spring AI versions, so check the documentation for your pinned versions before applying.

### 7.1. Illustrative Dependencies

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <!-- Prometheus metrics path -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>

    <!-- Choose one tracing bridge: e.g., OpenTelemetry -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>

    <!-- Path for sending traces via OTLP -->
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
```

Dependency versions should be managed by a **compatible Spring Boot/Spring AI BOM**. Model provider, vector store, and tool service dependencies must be added separately per project. Do not add the Brave bridge alongside the OTel bridge in the setup above.

### 7.2. Illustrative Application YAML

```yaml
spring:
  application:
    name: support-ai

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
```

In versions supporting this configuration:

- `/actuator/prometheus` lets Prometheus scrape metrics when the registry and endpoint are properly configured.
- `management.otlp.tracing.endpoint` directs the trace exporter to an appropriate OTLP/HTTP receiver.
- A sampling probability of `1.0` is useful in **development/test**; production must weigh cost, throughput, and privacy.

**Do not expose Actuator to the public Internet.** Enforce network controls, authentication, and authorization on Actuator endpoints. In containers/Kubernetes, `localhost` only works if the collector runs in the appropriate network namespace; otherwise use the actual hostname/service. These properties do not replace verifying version compatibility.

### 7.3. Two Separate Export Pipelines

```text
Metrics:
  Observation -> meter handler -> MeterRegistry
  -> /actuator/prometheus -> Prometheus -> dashboard

Traces:
  Observation -> tracing handler -> Tracer/bridge
  -> OTLP exporter -> collector/backend -> trace UI
```

**The Prometheus endpoint does not export traces**; the OTLP trace exporter also does not automatically export all metrics to OTLP. If you need OTLP metrics instead of Prometheus, configure an appropriate metric registry/exporter.

## 8. Practical Example: Custom Observations and Quality Metrics in Spring AI

Spring AI may provide observations for `ChatClient`, `ChatModel`, tool calling, and certain other components depending on version. **Do not assume every API and provider emits the exact same observation names or attributes.** Use built-in observations for model/tool calls and add custom observations at missing workflow boundaries.

### 8.1. Java Code Measuring End-to-End Workflow and Groundedness

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.chat.client.ChatClient;

public final class ObservedRagService {

    public enum Verdict { PASS, FAIL, NEEDS_REVIEW }
    public record Evidence(String context, int chunkCount) {}

    public interface AuthorizedRetriever {
        Evidence retrieve(String question);
    }

    public interface GroundingJudge {
        Verdict evaluate(String question, String context, String answer);
    }

    private final ChatClient client;
    private final ObservationRegistry observations;
    private final MeterRegistry meters;
    private final AuthorizedRetriever retriever;
    private final GroundingJudge judge;

    public ObservedRagService(
        ChatClient client,
        ObservationRegistry observations,
        MeterRegistry meters,
        AuthorizedRetriever retriever,
        GroundingJudge judge
    ) {
        this.client = client;
        this.observations = observations;
        this.meters = meters;
        this.retriever = retriever;
        this.judge = judge;
    }

    public String answer(String question) {
        return Observation
            .createNotStarted("app.ai.rag.request", observations)
            .lowCardinalityKeyValue("feature", "policy-qa")
            .observe(() -> {

                Evidence evidence = Observation
                    .createNotStarted("app.ai.rag.retrieval", observations)
                    .lowCardinalityKeyValue("feature", "policy-qa")
                    .observe(() -> retriever.retrieve(question));

                if (evidence == null || evidence.context().isBlank()) {
                    return "I do not have an appropriate source to verify this.";
                }

                String answer = client.prompt()
                    .system("""
                        Answer only based on the authorized CONTEXT.
                        If evidence is lacking, state the limitation.
                        """)
                    .user(u -> u.text("""
                        QUESTION: {question}
                        CONTEXT: {context}
                        """)
                        .param("question", question)
                        .param("context", evidence.context()))
                    .call()
                    .content();

                if (answer == null || answer.isBlank()) {
                    throw new IllegalStateException("Empty model answer");
                }

                Verdict verdict = Observation
                    .createNotStarted("app.ai.quality.groundedness", observations)
                    .lowCardinalityKeyValue("criterion", "groundedness")
                    .observe(() -> judge.evaluate(
                        question, evidence.context(), answer));

                // Count quality verdicts; do not confuse with execution duration.
                meters.counter("app.ai.quality.cases",
                    "criterion", "groundedness",
                    "verdict", verdict.name().toLowerCase())
                    .increment();

                return verdict == Verdict.PASS
                    ? answer
                    : "I do not have sufficient evidence to confirm this.";
            });
    }
}
```

**Example scope:** `AuthorizedRetriever` and `GroundingJudge` are **custom-designed interfaces**, not built-in Spring AI classes. A real retriever must filter by permissions and data version. A judge needs a rubric, authoritative sources, and separate error/timeout handling. If the judge throws an exception, Observation can record the technical error, yet `EVALUATION_ERROR` must be recorded in the grading report without automatically marking the answer as passed or failed.

Custom Observation `app.ai.rag.request` measures the **overall workflow**; built-in observations (when enabled) on `ChatClient`/`ChatModel` measure inner steps. Do not create two timers with the same name/tags for the same operation and misinterpret request volume as doubled.

### 8.2. Diagram of a Resulting Trace

```mermaid
flowchart TD
    Q["app.ai.rag.request (custom)"] --> R["app.ai.rag.retrieval (custom)"]
    Q --> C["ChatClient / ChatModel observation"]
    C --> T["Tool observation (when tool runs)"]
    Q --> E["app.ai.quality.groundedness (custom)"]
```

This is a **conceptual diagram**, not a claim that every real trace has this exact structure. An Advisor may perform retrieval inside the client call; open a trace from your running version to see actual span relationships.

## 9. Correlating Logs with Tracer and Trace Context

When tracing is active, you can access the current span via Micrometer Tracer:

```java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class EvaluationLog {
    private static final Logger log =
        LoggerFactory.getLogger(EvaluationLog.class);
    private final Tracer tracer;

    public EvaluationLog(Tracer tracer) {
        this.tracer = tracer;
    }

    public void record(String criterion, String verdict) {
        Span current = tracer.currentSpan();
        String traceId = current == null
            ? "not_available" : current.context().traceId();
        log.info("criterion={}, verdict={}, traceId={}",
            criterion, verdict, traceId);
    }
}
```

Spring Boot applications can automatically inject `traceId`/`spanId` into MDC/log patterns when correlation is configured properly. In that case, manually logging IDs in every log statement is unnecessary. If `currentSpan()` is `null`, investigate sampling/scope/tracing configuration; **do not invent your own ID and call it a distributed trace**.

### 9.1. What Should Logs/Traces Keep?

| Data | Where to store? | Notes |
|---|---|---|
| Model name, feature, criterion, outcome | Metrics and traces/logs when values are bounded. | Use consistent naming conventions. |
| Case ID, trace ID, operation ID | Access-controlled traces/logs/evaluation stores. | Do not put in metric tags. |
| Latency and token usage | Aggregated metrics and per-call data when needed. | Record units, usage source, measurement time. |
| Raw prompt/response text | Only in authorized stores, masked/redacted as needed. | Risks containing PII, API keys, confidential content. |
| Final tool outcome | Backend/operation store with provenance metadata. | Do not use span status as the source of truth. |

## 10. Metrics, Traces, Evaluation Records, and Business Outcomes

| Data | Primary question | Example |
|---|---|---|
| **Metric** | How often, what trend, latency distribution? | p95, model timeout rate, groundedness pass rate. |
| **Trace** | Which spans did this request traverse, which step was slow? | Retrieval 240 ms, model 1,200 ms, tool 300 ms. |
| **Log** | What details occurred around an error or decision point? | `WARN tool timeout`, standardized error code. |
| **Evaluation record** | Which claim was wrong, unsupported, or failed the rubric? | `caseId`, gold facts, expected/actual answer. |
| **Verified business outcome** | Did the real action complete? | `RefundCompleted` or backend status `FAILED`. |

Do not merge **technical execution success**, **quality verdict PASS**, and **business task success** into a single label.

### 10.1. A Tool Span Returning OK Can Still Be a Business Failure

```json
{
  "tool": "cancelBooking",
  "operationId": "CXL-501",
  "bookingId": "BK-102",
  "httpStatus": 200,
  "businessStatus": "FAILED",
  "reasonCode": "BOOKING_ALREADY_STARTED"
}
```

HTTP 200 / technical span OK shows the call returned a valid response. Yet the backend confirmed cancellation **failed**. If the assistant says "Cancelled successfully", evaluation must record `tool_result_consistency=FAIL`, even though the tool Observation threw no exception.

### 10.2. Metrics Worth Measuring

- **Technical reliability:** model errors, tool timeouts, retry counts.
- **Quality:** relevance, groundedness, and factual correctness on datasets with authoritative sources.
- **Output compliance:** JSON/schema pass rate and business constraint violations.
- **Task outcome:** verified success, partial, failure, and unknown from the backend.
- **Latency:** end-to-end p50/p95, retrieval/model/tool/evaluator durations.
- **Cost:** input/output tokens and estimated cost per *resolved task*.

Quality metrics are usually **built by the team**; merely adding a tracing bridge does not make them appear automatically.

## 11. Latency, Token Usage, and Cost: Limits of Observability

A `Timer` measures duration along a defined boundary. When designing dashboards, clarify:

- **End-to-end**: from request receipt to response completion per the API contract.
- **Retrieval**: query, rerank, and context preparation per instrumentation boundaries.
- **Model**: model interaction time per provider semantics.
- **Tool**: tool/backend call duration, explicitly defining whether retries are included.
- **Evaluation**: judge/fact checker/validator execution time.

**Do not sum per-stage p95 values** to infer request p95, because percentiles may come from different requests. Spans can also nest or run in parallel, so summing span durations does not necessarily equal end-to-end latency.

### 11.1. Token Cost

Some providers supply token usage, though not every streaming mode or model reports it uniformly. With pricing per 1 million tokens, a simple estimate is:

\[
\operatorname{ModelCost}
=\frac{T_{\mathrm{in}}P_{\mathrm{in}}
+T_{\mathrm{out}}P_{\mathrm{out}}}{10^6}
\]

Add any relevant costs if applicable: embeddings, reranker, tools, evaluation judge, and cached tokens/tier pricing per the price table at the time of execution. **Observation duration is not a model usage bill.**

### 11.2. Cost per Resolved Task

\[
\operatorname{CostPerResolvedTask}
=\frac{\text{total cost of requests in the evaluation set}}
{\text{number of validly resolved tasks}}
\]

If zero tasks were resolved, record `N/A`. Task completion must be verified by task-success criteria or an authoritative backend, not by assistant wording or `Observation.stop()`.

## 12. Two Common Configurations

### 12.1. Metrics-only

```text
ObservationRegistry
  -> metrics handler
    -> MeterRegistry
      -> Prometheus/metrics backend
```

You can have duration/counts with **no distributed traces**. That is expected if tracing is not configured.

### 12.2. Metrics + Tracing

```text
ObservationRegistry
  |-> metrics handler -> MeterRegistry -> metrics
  |-> tracing handler -> Micrometer Tracer -> bridge -> exporter -> spans
```

This connects one instrumented operation to both dashboards and traces. The two pipelines still retain independent retention, sampling, and access controls.

## 13. Symptom-Based Troubleshooting

| Symptom | Likely cause | What to check |
|---|---|---|
| Metrics appear but traces are empty | Missing bridge/handler/exporter, or traces sampled out. | Dependencies, Tracer bean, observation handler, sampler, collector/backend. |
| Observations exist but no timer | Registry lacks metrics handler, or meter/endpoint not exported. | Registry bean, meter name/tags, handler, scrape config. |
| RAG spans split into separate traces | Context lost across HTTP/executor/queue. | Propagation headers, scope, client/server instrumentation. |
| Streaming trace is too short | Measured only publisher creation, not completion. | Subscribe/termination hooks and reactive instrumentation. |
| Tool returns FAILED but error metric stays flat | Business rejection is not an exception. | Record tool outcomes separately from technical errors. |
| Timer double-counts | Manually instrumented same operation already covered by handler/framework timer. | Meter names, tags, operation boundaries. |
| Dashboard slow due to millions of series | `traceId`, `userId`, or request hash used as metric tags. | Cardinality and bounded labels. |
| Traces emitted in SDK but missing in backend | Wrong endpoint, TLS/auth, network, or collector config. | Exporter and collector logs, receiver/protocol. |
| Specific request missing from traces | Sampling or export failure. | Metrics/logs and trace sampling configuration. |
| p95 increases after prompt change | Longer prompt/context, provider latency, retries, judge. | Traces by version, token usage, used context, evaluation records. |

### 13.1. Diagnostic Order

1. Did the Observation actually start/stop or call `observe(...)`?
2. Did code inject the application-configured registry rather than an isolated one?
3. Do the metrics handler and `MeterRegistry` have the right meter/endpoint?
4. Are the tracing handler, tracer, bridge, and exporter present?
5. Are sampling/network/collector allowing spans through?
6. Do scope/context propagation preserve parent-child links?
7. When technical and business results differ, did you check the authoritative source?

Do not tweak the prompt just because traces are missing; verify first whether it is an **instrumentation issue**, not a quality bug.

## 14. Testing Wiring with Plain Micrometer

To test the Observation → MeterRegistry pipeline, use `SimpleMeterRegistry` instead of spinning up Prometheus:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

MeterRegistry meters = new SimpleMeterRegistry();
ObservationRegistry observations = ObservationRegistry.create();
observations.observationConfig().observationHandler(
    new DefaultMeterObservationHandler(meters)
);

Observation.createNotStarted("app.ai.test.retrieval", observations)
    .lowCardinalityKeyValue("feature", "policy-qa")
    .observe(() -> {
        // Test workload with no production side effects.
    });

long count = meters.get("app.ai.test.retrieval")
    .tag("feature", "policy-qa")
    .timer()
    .count();

// In JUnit: assertEquals(1L, count);
```

This test proves **the metrics handler recorded a timer**. It does not prove that a Tracer or exporter works.

### 14.1. What Should Tracing Tests Verify?

- Spans have expected names, durations, and attributes.
- Child spans nest properly under parent spans within the same scope.
- HTTP client/server propagates trace context across services.
- Executors/reactive flows preserve correlation as designed.
- Exceptions are flagged and scopes/observations close/stop properly.
- Collector/exporter receives data and sampling does not drop the test case.

Use a test exporter or mock backend compatible with your version instead of calling side-effecting external tools. For tool calling, use fixtures returning `SUCCEEDED`, `FAILED`, `PENDING`, and `UNKNOWN` to test answer logic independently of tracing.

## 15. Prompt/Model/Pipeline Regressions: Combining Metrics, Traces, and Evaluation

Suppose the same set of 100 RAG questions yields (**illustrative** figures):

| Metric | Baseline A | Candidate B | Hypothesis to test |
|---|---:|---:|---|
| p95 end-to-end | 1.7 s | 2.8 s | Is B slower at the model or retrieval step? |
| p95 retrieval | 250 ms | 270 ms | Small delta; inspect slow outliers. |
| Average input tokens | 2,300 | 5,700 | Context/prompt is longer. |
| Groundedness pass | 95% | 88% | B makes more unsupported claims. |
| Tool timeout rate | 2% | 2% | No sign of broad increase. |
| Estimated cost/request | 0.7 units | 1.2 units | B is more expensive. |

**Metrics** reveal the trend. **Traces** show where individual requests slow down. **Evaluation records** identify which claims are wrong and which evidence is missing. Compare across identical corpus snapshots, datasets, rubrics, load, and provider conditions; do not jump to "increased tokens are the sole cause".

### 15.1. Workflow for Investigating and Selecting a Version

1. Lock down the dataset, gold facts, tool fixtures, corpus, and rubric.
2. Record prompt version, model ID, pipeline version, and judge version.
3. Run baseline/candidate under matching conditions where possible.
4. Check hard gates: permissions, schema, critical facts, tool-result consistency.
5. Compare quality scores, cost, and latency among eligible candidates.
6. Open traces and logs for regressed cases, checking context and tool outputs.
7. Change one hypothesized cause and rerun the holdout set before deploying.

**An "OK" span does not equal quality PASS or task success.** Never use technical status alone to pick a new model.

## 16. Dashboards, Alerting, and Controlling Telemetry Cost

| Dashboard | Key metrics | Investigation path |
|---|---|---|
| **Reliability** | Request errors, tool timeouts, retries, rate limits. | Tool spans, error logs, backend status. |
| **Latency** | p50/p95 request, retrieval, model, evaluation. | Trace critical path, input tokens, retries. |
| **Quality** | Relevance/groundedness/factual correctness pass rates. | Case reports, gold evidence, prompt/corpus version. |
| **Tool correctness** | False-success claims, unknown/pending rate. | Operation ID, verified backend outcome. |
| **Cost** | Token usage, cost per request/resolved case. | Model/judge calls, reranker, and tools. |

Alerts should specify **threshold, window, sample size, feature, severity, and remediation action**. For instance, an alert for p95 exceeding an SLO on a defined workload should guide the team straight to representative traces/logs; an unscoped "AI is slow" alert is hard to act on.

### 16.1. Security and Overhead

Metrics: bound cardinality. Traces: sample appropriately, avoid creating a span per token. Logs: restrict raw prompts and sensitive payloads. Evaluation: store redacted datasets and versions for reproducibility. Exporters: monitor queues/drops and export duration. Every telemetry layer consumes CPU, memory, and I/O; observability should not become a major source of added latency.

## 17. Practice Exercise

A team deploys Spring AI with the following hypothetical setup:

```text
Dependencies:
  spring-boot-starter-actuator
  micrometer-registry-prometheus

Observations:
  /actuator/prometheus exposes app.ai.rag.request timer
  trace backend has no RAG spans
  API logs contain traceId
  tool service has a different trace from the API

Evaluation dataset (100 cases):
  groundedness pass dropped from 94% to 85%
  p95 latency increased from 1.9s to 2.7s
  tool call succeeded at HTTP layer but business status = FAILED
  assistant still said "Successfully cancelled"
```

### Questions

1. Explain why a duration metric can exist while traces are still missing.
2. List the layers that must be added between Observation and the tracing backend.
3. Identify three things to check when the tool service's span splits into a separate trace.
4. Why do HTTP 200 and an error-free span not prove cancellation succeeded?
5. Propose three metrics and two record types to diagnose the groundedness/latency regression.
6. Why should `traceId` and `orderId` not be used as Prometheus tags?
7. Outline an inspection sequence to compare two versions without confusing an exporter bug with a model bug.

### Suggested Answers

**1.** Metrics can be emitted via the metrics handler and `MeterRegistry`, while the tracing bridge/handler/exporter has not been configured yet. The Prometheus endpoint only serves metrics.

**2.** You need a tracing observation handler, Micrometer Tracer, a compatible OpenTelemetry/Brave bridge, an exporter/collector, and a backend; verify sampling, propagation, and endpoints. Spring Boot Actuator can auto-configure these components when appropriate dependencies are present.

**3.** Check HTTP client/server instrumentation, propagation headers, scope across thread/executor boundaries, sampling, and exporters on both services. Do not rely solely on logs containing `traceId` to prove trace propagation is working properly.

**4.** HTTP 200 reflects technically receiving a response; if the payload says `FAILED`, the business action failed. The assistant must reflect the verified tool result instead of fabricating a success confirmation.

**5.** Metrics: end-to-end p95, groundedness pass rate, input token usage or tool timeout rate. Records: evaluation cases with gold evidence, and traces/logs indexed by access-controlled request/operation ID. Use traces to locate slow steps, and evaluation data to spot unsupported claims.

**6.** Unique IDs cause high cardinality, increase cost, and can leak data. They belong in protected logs/traces or business data stores.

**7.** Confirm the telemetry pipeline works, lock dataset/rubric/corpus, run baseline/candidate, compare metrics, inspect traces, verify quality verdicts and business outcomes, then retest with controlled changes.

## 18. Key Takeaways

**`ObservationRegistry`** coordinates the Observation lifecycle and handlers. **`MeterRegistry`** manages measurements such as Counter/Timer/Gauge; turning Observations into metrics requires a metrics handler path. **Tracing bridge** connects Micrometer Tracing to a concrete tracer; seeing spans requires a functioning tracing handler, tracer, exporter, and backend. In Spring AI, leverage built-in observations, add custom observations for RAG/evaluation when needed, manage cardinality and context propagation, and clearly separate **technical execution**, **quality verdict**, and **verified business outcome**. Only when metrics and traces are recorded accurately can you trust them to analyze quality, latency, and cost across versions.

### References

- [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): `ObservationRegistry`, handlers, and lifecycle.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): context, conventions, scope, and events.
- [Micrometer — Meter Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): `MeterRegistry` and meter types.
- [Micrometer Tracing — Reference](https://docs.micrometer.io/tracing/reference/index.html): tracer, bridges, and context propagation.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): auto-configuration and actuator.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): metrics registries and exporters.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): ChatClient/ChatModel/tool observability by version.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): spans and distributed trace context.
