# Building a Span Tree for HTTP, ChatClient, Advisors, Models, and Tools

An HTTP request to a Spring AI application can trigger a chain of operations: a controller receives the question, `ChatClient` runs its advisor chain, an advisor performs RAG retrieval, `ChatModel` calls the model provider, the model requests a tool execution, the application invokes the tool, and then sends the result back to the model. If we only log "request completed in 3 seconds", we do not know whether those 3 seconds were spent mainly on vector search, the model, the tool, or waiting for retries. If relevance and fact-checking scores drop after changing a prompt or model, it is also hard to determine which RAG sources and facts were fed into the answer.

In the **Trace Design** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module, we will build a **span tree** that represents causal relationships from HTTP through `ChatClient`, advisors, models, retrieval, and tools. This design also supports dataset-based evaluation, relevance/groundedness/fact-checking rubrics, RAG/tool-calling flow inspection, and comparing metrics, traces, tokens, cost, and latency across prompt, model, and pipeline versions.

The goal is not "the more spans, the better", but having **the right operational boundaries, accurate parent–child relationships, proper metadata, and no exposure of sensitive data**. A good trace must answer: which operation occurred, after which operation, how long it took, where errors happened, how many times the model and tools were called, which versions ran, and why a case was graded PASS/FAIL or could not be graded by an evaluator.

## 1. How do trace, span, event, metric, and log differ?

| Concept | Description | Example in Spring AI |
|---|---|---|
| **Trace** | The entire sequence of linked operations belonging to one processing flow | A policy-question request from HTTP to RAG, model, and tool |
| **Span** | A unit of work with start/end timestamps, parent, attributes, and status | `vectorstore.search`, `chat.model.call`, `tool.getOrderStatus` |
| **Span event** | An instantaneous occurrence inside a span; has no independent duration interval | `retry_scheduled`, `fallback_selected` |
| **Span link** | Relates one span/trace to another span/trace **without requiring a parent–child relationship** | A batch evaluator reprocessing the answer of an already completed request |
| **Metric** | Aggregated measurement across low-cardinality labels | p95 latency, 429 rate, token count, estimated cost |
| **Log** | Event/detail record that can include a trace ID | A case blocked due to source filter or invalid tool arguments |

A **span** typically contains:

- **Trace ID:** identifier linking spans belonging to the same trace.
- **Span ID:** identifier of the current span.
- **Parent span ID:** identifier of the span that triggered this work, if any.
- **Name:** a stable, meaningful operation name, e.g., `app.ai.answer`.
- **Start/end, duration:** lifetime interval.
- **Attributes/tags:** structured metadata; must be controlled for security and cardinality.
- **Status/error, events, links:** error cause, key milestones, and cross-trace links.

A span is a **unit of time for an operation**, not a unit of data. Do not create a separate span for each token when a streaming model call produces thousands of tokens; doing so introduces heavy overhead and hurts observability. Instead, record milestones such as "first token received" as appropriate events/metrics and measure the time from request to first token (*TTFT*).

### 1.1. Why do we need parent–child relationships?

If a `rag.retrieve` span sits under an `app.ai.answer` span, the viewer understands retrieval is part of processing the answer. If the model requests a tool while generating an answer, the tool span needs to be linked to the appropriate model invocation/orchestration chain. That relationship lets us read the trace as a **causal timeline** instead of an unordered list of logs.

**Do not assume:** child span durations can overlap. Summing all child durations usually **does not equal** the parent duration; to identify bottlenecks, inspect the critical path, concurrency, and actual elapsed time between operations.

## 2. Designing a reference span tree

Consider a hypothetical `POST /api/answers` endpoint for a policy chatbot. The application uses `ChatClient`, a document retrieval advisor, and a model allowed to call the sandbox tool `getOrderStatus`. The target trace tree might look like this:

```text
SERVER POST /api/answers                    [root, HTTP request]
└── app.ai.answer                           [business operation]
    └── spring-ai.chatclient                [logical chat request]
        ├── advisor.rag                     [advisor processing]
        │   └── rag.retrieve                [retrieval step]
        │       ├── embedding.query         [query embedding, if needed]
        │       │   └── CLIENT POST /embeddings
        │       └── vectorstore.search      [topK/filter/reranker]
        ├── chat.model.call                 [model turn 1]
        │   └── CLIENT POST /chat/completions
        ├── tool.getOrderStatus             [tool execution, if called]
        │   └── CLIENT GET /sandbox/orders/{id}
        └── chat.model.call                 [model turn 2 after tool]
            └── CLIENT POST /chat/completions
```

This is a **conceptual reference tree**, **not a guaranteed span naming or parent–child hierarchy created by default by Spring AI**. Depending on the Spring AI version, a model call may be a child of an observation for the model/tool loop, an advisor may be instrumented in a different order, and an HTTP client span may be emitted automatically by another library. Inspect the actual trace before adding manual spans to avoid creating **two layers of spans duplicating the same work**.

### 2.1. How to read the tree

| Layer | Responsibility | Questions the trace must answer |
|---|---|---|
| HTTP server | Receive request, routing, status | Which endpoint is slow or failing? |
| Application operation | Measure overall business flow | How long did the entire question take? |
| ChatClient | Connect application request with advisors/model | How many steps did one chat turn take? |
| Advisor | Execute retrieval, memory, policy, or guardrails | Which advisor added context or blocked the call? |
| Retriever/vector store | Fetch documents by query, filter, and index | Were the right source IDs, topK, and tenant found? |
| Model/embedding | Call inference and receive usage | What are provider latency, tokens, retries, and model ID? |
| Tool | Run callback or call external system | Which tool, were args valid, how many calls, where did it fail? |

In an application that **does not use an advisor for RAG retrieval**, there may be an `app.rag.retrieve` span **before** `ChatClient`, after which the application manually assembles context into the prompt. In that case, do not force retrieval to become a child of a non-existent advisor span. The span tree must reflect the **actual program design**.

### 2.2. Illustrating the path of a request with a tool

```mermaid
sequenceDiagram
    participant U as HTTP Client
    participant H as Spring MVC Controller
    participant C as ChatClient
    participant A as RAG Advisor
    participant V as Vector Store
    participant M as Chat Model
    participant T as Sandbox Tool
    U->>H: POST /api/answers
    H->>C: prompt().call()
    C->>A: before / around advice
    A->>V: similaritySearch(query, filter)
    V-->>A: context + document IDs
    A-->>C: enriched request
    C->>M: generate with context
    M-->>C: tool call getOrderStatus
    C->>T: execute tool callback
    T-->>C: result
    C->>M: continue conversation with tool result
    M-->>C: final answer + usage
    C-->>H: ChatClient response
    H-->>U: HTTP response
```

This diagram describes the **business flow**. In some Spring AI versions/configurations, the tool-calling loop may be orchestrated by `ChatModel`/a tool-calling manager, so the actual spans will reflect that location. What matters is being able to **see both model turns and the tool execution** rather than just a single "chat succeeded" span.

## 3. Name spans by operation, not by data

Span names should be **stable, low-variance, and describe an operation**. The names in the table below are **application-proposed conventions**, not assertions of Spring AI or OpenTelemetry default names:

| Operation | Suggested name | Low-cardinality metadata |
|---|---|---|
| Answer business flow | `app.ai.answer` | `feature=policy_assistant`, `mode=rag` |
| Build RAG context | `app.ai.context.build` | `strategy=vector_search` |
| Retrieval | `app.ai.retrieve` | `retriever=pgvector`, `result=hit/miss/error` |
| Model generation | `app.ai.model.generate` | `provider`, `model_family`, `result` |
| Tool execution | `app.ai.tool.execute` | `tool_name=getOrderStatus`, `result` |
| Quality evaluation | `app.ai.evaluate` | `rubric=groundedness`, `status` |
| Citation validation | `app.ai.citation.validate` | `validation=pass/fail` |

**Avoid span names like** `rag.retrieve.DH-001`, `ask.user@example.com`, or `query-<entire question>`. They create high cardinality and leak data. For HTTP, use normalized route templates such as `POST /api/orders/{id}` rather than raw URLs containing real order IDs.

### 3.1. Automatic spans vs. manual business spans

The Spring Boot/Micrometer ecosystem can emit observations for HTTP server/client; Spring AI provides observation points for many AI components depending on version and configuration. Divide responsibilities as follows:

1. **Automatic:** HTTP request, HTTP client, model call, vector store, or tool if the current integration already instruments them properly.
2. **Manual:** spans carrying **business** meaning that auto-instrumentation does not understand, such as `app.ai.answer`, `app.ai.citation.validate`, `app.ai.evaluation.case`.
3. **Events:** retries, fallbacks, filter application, context truncation, policy version selection.
4. **Result store:** questions, answers, source IDs, and detailed rubrics stored separately under access control instead of cramming everything into spans.

If an `app.ai.retrieve` span merely wraps a single `vector.store.query` observation and both measure the exact same duration without adding information, consider removing one layer. Conversely, `app.ai.retrieve` can be useful if it encompasses **embedding + vector search + reranking + metadata validation** as a broader business operation.

## 4. Starting from the HTTP root span

In a Spring Boot application with tracing enabled, an incoming HTTP request to Spring MVC/WebFlux typically gets a **server observation/span** created by the observability system; child operations running in the same context attach to it. There is no need to manually create another root span inside the controller when an HTTP span already exists.

### 4.1. Information that belongs at the HTTP layer

| Attribute/information | Benefit | Limitation |
|---|---|---|
| HTTP method and route template | Group latency by stable API | Do not record raw paths with sensitive IDs |
| Status code | Distinguish 2xx, 4xx, 5xx | HTTP 200 does not prove the answer is correct |
| Categorized error type | Diagnose timeout/schema/config | Do not record exception messages containing secrets |
| Request duration | End-to-end p50/p95/p99 | Does not replace granular model latency |
| Trace ID | Correlate logs, metric exemplars, and spans | Do not use trace ID as a metric label |
| Business correlation ID | Link evaluation dataset/case | Must validate/sanitize untrusted data |

**An HTTP 200 with a wrong answer is not an HTTP error.** Content errors must be recorded in the **evaluation result** as `FAIL` or a score, not by misreporting the HTTP status as 500. A request can succeed technically while being graded ungrounded by a judge.

### 4.2. Context must propagate down the call chain

The Trace ID and parent span are carried by the **context** managed by the tracing system. When a request crosses into a thread pool, `CompletableFuture`, Reactor, a message queue, or another service, **do not assume ThreadLocal follows automatically**. Use a context propagation mechanism compatible with Micrometer/OTel and the actual framework.

Without context propagation, a tool HTTP call or model call may become a new trace root, breaking the span tree. A trace viewer will then show HTTP ending at `ChatClient`, while model/tool calls appear as unrelated requests.

## 5. Integrating Micrometer Observation, Tracing, and OpenTelemetry

In Spring Boot/Spring AI, **Micrometer Observation** provides the API for recording operations, which can be translated into **metrics** and **traces** when observation handlers, a tracing bridge, and an exporter are configured. **OpenTelemetry** is an ecosystem of semantic conventions, propagation, and telemetry collection; simply adding a dependency does not automatically export every span.

A common setup (illustrated for Spring Boot 3.x; verify against your actual BOM and version) includes:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    // Choose the Spring AI starter for the model/provider in use:
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'

    // Micrometer Tracing bridge and OTLP exporter:
    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
```

**Example limitations:** Spring Boot 3.x and newer generations may differ in starter/module names and exporter configuration paths. Pin the Spring AI BOM together with a compatible Spring Boot version and use the dependencies appropriate for your deployment; do not mix an older starter with newer configuration and assume tracing will work.

A typical structured configuration in `application-observability.yml`:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0  # Example only for a controlled test environment.
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
```

The OTLP endpoint above is an example for a collector/test backend; for production, adjust it to match your collector, TLS/authentication policies, and Boot version. **Do not enable 100% sampling and store full prompts/outputs in production without assessing cost and data risk.** In small integration tests, a 1.0 rate helps inspect full parent/child trees; in production, apply an appropriate sampling policy and consider tail sampling at the collector if you need to prioritize slow/error traces.

### 5.1. Telemetry processing pipeline

```mermaid
flowchart LR
    APP["Spring Boot / Spring AI"]
    OBS["Micrometer ObservationRegistry"]
    TR["Micrometer Tracing bridge"]
    EXP["OpenTelemetry / OTLP exporter"]
    COL["Collector / pipeline"]
    UI["Trace backend (Tempo / Jaeger / equivalent)"]
    APP --> OBS --> TR --> EXP --> COL --> UI
    OBS --> MET["Metrics registry / Prometheus"]
```

This diagram shows general responsibilities. Metrics and traces may flow through different exporters/backends; not every `Observation` automatically emits a span unless a tracing handler is configured.

### 5.2. Verify before adding instrumentation

After enabling tracing, send a real request through `POST /api/answers` and check the viewer:

- Is there a server span with the right method/route?
- Do `ChatClient` or the model already emit built-in observations/spans?
- Is there an outbound HTTP client span for the provider?
- Are there retrieval/vector store/tool spans?
- Are parent/child relationships accurate, or do detached roots appear?
- Are prompts/answers/API keys accidentally logged into spans or logs?

Only after this step should you decide where manual spans are needed. Span count is **not** a measure of instrumentation quality.

## 6. Adding business spans for ChatClient and RAG

### 6.1. Using ObservationRegistry in a service

One way to add business spans is wrapping an operation with `Observation`. The snippet below illustrates the common Micrometer Observation API, assuming Spring Boot provides `ObservationRegistry` and `ChatClient.Builder` beans:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class AnswerService {
    private final ObservationRegistry observations;
    private final ChatClient chatClient;

    public AnswerService(
            ObservationRegistry observations,
            ChatClient.Builder chatClientBuilder) {
        this.observations = observations;
        this.chatClient = chatClientBuilder.build();
    }

    public String answer(String question) {
        return Observation.createNotStarted(
                        "app.ai.answer", observations)
                .lowCardinalityKeyValue("feature", "policy_assistant")
                .lowCardinalityKeyValue("operation", "answer")
                .observe(() -> chatClient.prompt()
                        .system("""
                            Answer using reliable sources; do not fabricate facts.
                            """)
                        .user(question)
                        .call()
                        .content());
    }
}
```

When invoked inside an **active** HTTP context, the `app.ai.answer` observation can become a child span of the request; model/advisor spans produced inside `observe(...)` will attach under that context if instrumentation and propagation are properly configured. `Observation.observe(...)` manages start/stop and error recording at the callback boundary; there is no need to create a second root span.

**Important note:** In this snippet, `app.ai.answer` only describes one composite operation. The ChatClient/advisor/model/tool layers **must be emitted by their corresponding instrumentation or manually instrumented by the application**. Simply wrapping a controller with one Observation **does not automatically generate a detailed span tree** if the inner components are not observed.

### 6.2. Adding spans for application-orchestrated retrieval

If RAG runs before `ChatClient`, you can instrument the retrieval layer separately:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

final class ObservedRetriever {
    private final VectorStore vectorStore;
    private final ObservationRegistry observations;

    ObservedRetriever(
            VectorStore vectorStore,
            ObservationRegistry observations) {
        this.vectorStore = vectorStore;
        this.observations = observations;
    }

    List<Document> find(String question) {
        return Observation.createNotStarted(
                        "app.ai.retrieve", observations)
                .lowCardinalityKeyValue("strategy", "vector_search")
                .observe(() -> vectorStore.similaritySearch(
                        SearchRequest.builder()
                                .query(question)
                                .topK(4)
                                .build()));
    }
}
```

In some Spring AI versions, `VectorStore` already emits observations for similarity search. In that case, the `app.ai.retrieve` span should represent **the entire retrieval step** (including query rewrite, embedding, search, reranking, and filtering) rather than merely duplicating a single call without adding value.

`Document` results, chunk contents, scores, and source IDs should be stored according to a **result store or controlled trace** policy; do not blindly put full document text into metric labels or high-cardinality span attributes. You can record `retrieval.hit_count`, `top_k`, and `filter_applied=true` as low-sensitivity metadata; `sourceIds` generally belong in per-case details in the result store.

### 6.3. Advisors in traces

Spring AI advisors can handle multiple steps: appending history, RAG retrieval, policy checks, query rewriting, and output processing. Therefore, distinguish between them:

| Advisor | Expected span or event | Diagnostic question |
|---|---|---|
| Memory advisor | `advisor.memory.read/write` or related events | Was the wrong conversation ID read; how many history turns exist? |
| RAG advisor | `advisor.rag`, retrieval child spans | Which documents were injected into the prompt? |
| Query rewrite | `advisor.query.rewrite` | Did the model alter the query and distort its meaning? |
| Guardrail/policy | `advisor.policy.check` | Why was the answer blocked or routed to fallback? |
| Output parser/validator | `advisor.output.validate` | Which output failed formatting? |

**Do not assume Spring AI emits these exact span names**: they are **a proposed observability model**. If an advisor already has built-in observations in your version, attach valid tags/events or create a broader business span instead of inserting meaningless wrapper layers.

When writing a custom advisor, place instrumentation **around the actual work performed by the advisor**, not merely around constructing request objects. For example, a RAG advisor should measure constructing the retrieval query, calling embedding/search, processing context, and passing the request to the rest of the chain; do not wrap the entire generation loop in a retrieval span if you want retrieval latency isolated.

## 7. Model spans: distinguishing logical call, attempt, and provider HTTP

When `ChatClient` calls a model, several layers may appear:

```text
app.ai.answer
└── chatclient.request          # 1 logical user request
    ├── chat.model.turn-1       # model turn deciding tool call (example)
    │   ├── provider.http       # HTTP/SDK transport attempt
    │   └── provider.http       # retry after previous attempt returned 503
    ├── tool.getOrderStatus
    └── chat.model.turn-2       # model uses tool result to generate final answer
        └── provider.http
```

This is a **logical** diagram, not a fixed SDK structure. If the provider SDK retries internally inside a single model call, individual transport attempts might not be instrumented as separate spans at the Spring AI layer. Use HTTP client/provider request logs or appropriate telemetry to know the **actual request count**.

### 7.1. Do not conflate different measurements

| Measurement | Scope |
|---|---|
| `ChatClient duration` | Advisor chain, model turns, tool loop, and response handling depending on implementation |
| `Model call duration` | One logical model invocation |
| `Provider HTTP duration` | One outbound request or attempt |
| `Time to first token (TTFT)` | From streaming request start to the first token |
| `Generation duration` | Content generation duration per explicit measurement definition |
| `Tool duration` | Tool callback/HTTP duration |
| `Total answer latency` | From application request to final answer |

With streaming, a model span can last as long as **consuming the entire stream**, not just receiving response headers. If the callback is cancelled, record cancellation rather than treating partial content as a completed answer. Different latency measurements must have clear names and scopes to be comparable across versions.

### 7.2. Which span owns tokens and cost?

One logical answer may include:

- Input/output tokens of the **application model**, including model calls before and after tools.
- Tokens of the **embedding model** during query or document ingestion.
- Tokens of the **judge model** if evaluation runs during or after the request.
- Failed attempts may still incur tokens/cost if the provider received the request.

Do not double-count tokens across nested spans. Pick a single source of truth for usage per provider invocation, aggregated by `component` and `attemptId`. If the SDK only returns usage in the final response, timed-out attempts may lack usage data; mark them **unknown/estimated** instead of defaulting to 0.

### 7.3. Model/version labels

For regression analysis, record `provider`, `modelId`, `modelRevision` if available, `promptVersion`, `samplingConfigVersion`, and `toolSchemaVersion`. `modelId` can take many values across providers/aliases, so control cardinality in **metrics**. On individual traces, detailed metadata may be kept if it contains no sensitive data and the backend permits it.

## 8. Tool spans and the tool-calling loop

A question like "Where is order DH-001?" may cause the model to call `getOrderStatus`. If only the initial and final model calls are visible without tool spans, it is hard to tell whether the model passed invalid arguments or the lookup service was slow or wrong.

### 8.1. Boundaries to instrument

1. **Tool decision (model output):** which tool the model proposes and how that inference turn ends.
2. **Tool dispatch:** framework validates tool name, schema, permissions, and selects the callback.
3. **Tool execution:** callback executes, potentially calling external HTTP/databases.
4. **Tool result handling:** application normalizes the result and feeds it back to the model.
5. **Subsequent model turn:** model uses the tool output to produce the final answer.

Only steps with **distinct duration and diagnostic value** need spans; brief checks can be events/attributes on the tool span. For example:

```text
chat.model.turn-1
  └── provider.http                 # model returns tool request
tool.getOrderStatus                 # callback executed
  ├── validate.arguments            # if worth measuring separately
  └── CLIENT GET /sandbox/orders/{id}
chat.model.turn-2
  └── provider.http                 # model answers after tool
```

### 8.2. Sandbox tool with its own Observation

Example with Spring AI `@Tool` annotation and a sandbox service; verify exact API names against your project's SDK version:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class ObservedOrderTools {
    private final ObservationRegistry observations;
    private final OrderSandbox sandbox;

    public ObservedOrderTools(
            ObservationRegistry observations,
            OrderSandbox sandbox) {
        this.observations = observations;
        this.sandbox = sandbox;
    }

    @Tool(description = "Look up order status in sandbox")
    public String getOrderStatus(
            @ToolParam(description = "Test order ID")
            String orderId) {

        return Observation.createNotStarted(
                        "app.ai.tool.execute", observations)
                .lowCardinalityKeyValue(
                        "tool.name", "getOrderStatus")
                .observe(() -> sandbox.getStatus(orderId));
    }
}

interface OrderSandbox {
    String getStatus(String orderId);
}
```

Do not put real `orderId` values into low-cardinality tags. For tools with side effects such as creating/modifying orders, grant only **least-privilege sandbox APIs** in tests. If callbacks are already instrumented automatically by Spring AI, adding `app.ai.tool.execute` may duplicate spans; inspect the trace viewer to determine whether the wrapper adds value.

### 8.3. Questions a tool trace must answer

| Issue | Signal in trace |
|---|---|
| Model picked the wrong tool | `tool.name` is outside the expected set for the case |
| Wrong arguments | Validation failure or comparing sanitized arguments against the golden tool trace |
| Unnecessary repeated calls | Multiple tool spans with the same function in the same case |
| Slow tool | Tool duration dominates adjacent spans |
| Tool HTTP 429/503 | Child HTTP client span reports error status and retries |
| Unauthorized tool call | Dispatcher blocks before callback executes |
| Tool returned right data, wrong answer | Tool span succeeded; post-tool generation turn has content error |

**Wrong tool arguments are deterministically verifiable**, without necessarily needing an LLM judge. Conversely, whether the final answer accurately reflects the tool result may require a rubric and reference facts.

## 9. W3C Trace Context and distributed calls

When an application calls other services (HTTP tools, a vector database via a gateway, an evaluator job), the span tree can cross process boundaries. The **W3C Trace Context** standard defines common headers:

```http
traceparent: 00-<32-hex-trace-id>-<16-hex-parent-id>-01
tracestate: <vendor-specific-trace-context>
```

This is a **structural template**, not a valid HTTP header to send verbatim: placeholders must be valid hex values and properly formatted context. Tracing libraries generate and propagate them automatically when configured; **never construct trace IDs from user IDs**.

### 9.1. Propagation boundaries to verify

- **HTTP server → service/ChatClient:** business span is a child of the incoming request.
- **Service → provider HTTP client:** outbound span carries valid in-process trace context when appropriate for the client.
- **Service → sandbox tool HTTP:** propagate context to **trusted** internal services; tracing on the receiving service can attach to the same trace.
- **Async tasks / thread pools:** preserve context across thread switches or Reactor pipelines.
- **Message queue / batch evaluator:** use messaging propagation or **span links** when async work no longer has a direct parent–child relationship.

**Security caution:** do not send baggage containing emails, API keys, raw prompts, or personal data over HTTP. For external LLM providers, forwarding `traceparent` externally is not mandatory if unsupported or disallowed by policy; many providers issue their own request IDs. Record a **sanitized providerRequestId** and correlate it with the client span in your observability system.

### 9.2. Do not force async calls into an overly long trace

An HTTP request may finish returning an answer, and a worker may run quality evaluation **several minutes later**. Do not try to hold the HTTP server span open until the judge finishes. A sound approach:

```text
TRACE A: user request
  SERVER POST /api/answers
    app.ai.answer
      chatclient / retrieval / model / tool

TRACE B: async evaluation
  app.ai.evaluation.case
    judge.model.call
    result.persist
  link / correlation -> answer span of TRACE A
```

On backends supporting **OpenTelemetry span links**, link to the answer span's context; otherwise, store `runId`, `caseId`, `answerTraceId`, and `judgeTraceId` in the result store. A **correlation key in a database does not automatically create a span link**; distinguish the integration level clearly. Result records must also include prompt/model/index/rubric versions for A/B comparison.

## 10. What belongs in spans, metrics, and the result store?

Stuffing every prompt, answer, document, and token count into spans makes traces bloated, expensive, and prone to leaking data. Use a **tiered data design**:

| Data | Span attributes/events | Metric labels | Protected result store |
|---|---|---|---|
| Operation, status, provider | Yes | Yes if low-cardinality | Yes |
| Prompt/model/rubric **version** | Yes, controlled | Only if cardinality is bounded | Yes |
| `runId`, `caseId`, trace ID | Yes per policy | **No** | Yes |
| Duration, retry count | Yes/derived | Histogram/counter metric | Yes |
| Token count/estimated cost | Yes per component | Appropriate counter/distribution | Yes |
| Full prompt/answer | Usually **no** | **No** | Only if permitted, with redaction/retention |
| Source IDs, retrieved chunks | IDs possible per policy | **No** | Yes, with content hash |
| Tool arguments | Sanitized only | Tool name/status only | Conditionally, with sensitive data masked |
| API key/session token | **No** | **No** | **No** |

In sensitive-data environments, even `conversationId` or test order IDs may need hashing or pseudonymization. Storing a **hash** of the prompt/corpus proves versions stayed unchanged; a hash **cannot reconstruct** content when replay is needed, so a separate access-controlled artifact store may be required.

### 10.1. Low-cardinality vs. high-cardinality

Micrometer Observation distinguishes how key-values are attached for metrics vs. tracing. Only attach **low-variance** values like `operation=answer`, `provider=openai`, `status=ERROR` as low-cardinality keys. Per-request IDs must not enter metrics. Per-case details can be stored in bounded tracing/result stores under policy—never skip PII controls just because something is labeled "high-cardinality".

Example to avoid:

```java
// WRONG: each question can create a separate metric series and leak content.
observation.lowCardinalityKeyValue("question", question);
```

Replace with:

```java
// RIGHT DIRECTION: group by feature and store question separately if permitted.
observation.lowCardinalityKeyValue("feature", "policy_assistant");
observation.lowCardinalityKeyValue("answer.mode", "rag");
```

## 11. Linking traces with relevance and fact-checking evaluation

The span tree primarily measures **what happened inside the system**; it does not grade answer quality on its own. To connect with evaluation, each case needs a **structured result**:

```json
{
  "runId": "eval-run-example",
  "caseId": "rag-017",
  "variant": "prompt-B",
  "datasetVersion": "policy-eval-v3",
  "promptVersion": "rag-prompt-07",
  "modelId": "configured-app-model",
  "indexVersion": "policy-index-v2",
  "rubricVersion": "groundedness-v2",
  "retrievedSourceIds": ["policy-v2"],
  "answerTraceId": "trace-id-placeholder",
  "judgeTraceId": "judge-trace-placeholder",
  "judgeStatus": "PASS",
  "relevanceScore": 2,
  "groundednessScore": 2,
  "factCheckStatus": "PASS",
  "toolAccuracyStatus": "NOT_APPLICABLE",
  "appInputTokens": 560,
  "appOutputTokens": 72,
  "judgeInputTokens": 210,
  "judgeOutputTokens": 37,
  "appLatencyMs": 1420,
  "judgeLatencyMs": 670,
  "estimatedAppCost": null,
  "estimatedJudgeCost": null
}
```

**This data is purely illustrative**, not real measurements or evaluation scores. Separate `judgeStatus` (PASS/FAIL/INVALID/ERROR), relevance/groundedness scores, factuality checking against authoritative sources, and tool status. `estimatedCost=null` denotes cost could not be reliably computed, not 0.

### 11.1. Distinguishing technical failures from quality failures

| Scenario | Look in trace | Look in result store |
|---|---|---|
| Retriever returned stale source | `vectorstore.search` completed, IDs out of effective range | Groundedness may score high against wrong source, fact checking FAILS |
| Model misused context | Retrieval completed, model span normal | Groundedness/factuality FAIL |
| Tool called with wrong order ID | Tool span has sanitized arguments differing from expected | Tool accuracy FAIL |
| Provider timeout | Model/client span fails with timeout/504 | Application or judge ERROR |
| Judge returned invalid JSON | Judge model span returned normal response, parser/validator failed | INVALID, not content FAIL |
| Judge falsely graded PASS | Trace has complete evidence, no exceptions | Golden case exposes false pass |
| Cache served stale answer | Missing provider span, cache-hit event | Live result no longer matches baseline |

If an administrator only checks that a span has status OK, they cannot conclude the answer is high quality. If they only see a judge verdict FAIL, they do not yet know whether the fault lies in retrieval, the model, or a tool. **Traces and evaluation must be read together.**

### 11.2. Comparing versions

When changing prompts, models, or pipelines across the same dataset/rubric, store `appTraceId`/`judgeTraceId` for each case across both variants. If prompt B increases latency:

1. Do the retrieval spans of A and B have the same topK, filters, and duration?
2. Did the number of model calls/attempts/tool calls increase?
3. Did input tokens increase due to longer context or chat memory?
4. Did tools retry or call slower APIs?
5. Did the judge score differently because the rubric or judge prompt changed?
6. Did the rate of cases without a valid verdict (INVALID/ERROR) increase?

Never compare two versions by PASS score alone if the dataset, index, or rubric changed; traces and the run manifest expose confounding factors.

## 12. Sampling, retention, and security strategies

### 12.1. Head sampling vs. tail sampling

- **Head sampling:** decides early at the start of a trace. Lower cost, but may drop slow or failing traces discovered later.
- **Tail sampling:** the collector decides whether to keep a trace **after** observing signals like duration and errors; requires extra resources, buffering, and rules for incomplete traces.
- **Debug/test sampling:** in isolated integration tests, you can collect all traces to verify structure; production must use a different policy.

Especially for evaluation systems, do not keep only PASS traces or only FAIL traces. Keep a controlled representative sample of **PASS, FAIL, INVALID, ERROR, timeouts, and 429s**, prioritizing critical or regressed cases for investigation. **Metric counts** must reflect all cases/attempts by design, not rely on sampled trace counts.

### 12.2. Do not turn instrumentation into a new risk

| Risk | Mitigation |
|---|---|
| Prompts and documents contain PII | Disable content logging by default; apply allowlists/redaction |
| Tool arguments contain secrets | Record only tool name, validation status, and safe field names |
| API keys appear in headers/exceptions | Sanitize and mask before exporting telemetry |
| High metric cardinality | Stable labels; restrict IDs |
| Trace backend retains data too long | TTL/retention, access controls, and auditing |
| Slow or failing exporter slows requests | Async queues/exporters, backpressure, and resource limits |
| Huge traces from streaming | Aggregated events; never emit per-token spans |
| Sampling drops important cases | Store Trace ID in result store and retain by risk policy |

**Enabling tracing must never silently alter business behavior.** When the exporter is unavailable, the system must degrade telemetry gracefully per policy rather than marking answers PASS or leaking data via fallback debug logs.

## 13. Testing the span tree instead of just admiring a pretty chart

A good integration test does not just assert that a trace exists, it checks **relational semantics**. Using a fake model and an observation registry/test exporter, you can verify:

| ID | Scenario | Assertion |
|---|---|---|
| `TRACE-01` | HTTP request calls service | Server span and business span share the same trace |
| `TRACE-02` | Business span calls ChatClient | ChatClient/model spans belong to the same trace and context |
| `TRACE-03` | RAG advisor calls retrieval | Retrieval executes in the proper flow, recording results/metadata |
| `TRACE-04` | Model requests tool then continues | Tool execution and all actual model turns are observed |
| `TRACE-05` | Internal HTTP service tool | Outbound client and inbound server spans are linked when propagation is enabled |
| `TRACE-06` | Model call throws timeout | Span marked error/exception recorded; result is ERROR |
| `TRACE-07` | Model returns wrong answer but HTTP succeeds | HTTP does not automatically become error; evaluation FAILS separately |
| `TRACE-08` | Retry HTTP 503 → 200 | Captures attempts, initial failure, and final success |
| `TRACE-09` | Async evaluator runs after HTTP | Has span link/correlation; does not extend HTTP root |
| `TRACE-10` | Two cases run concurrently | No mixed conversations, span parents, or result IDs |
| `TRACE-11` | Prompt contains fake PII/API key | Does not appear in unauthorized attributes/logs |
| `TRACE-12` | Streaming cancelled | Proper cancellation/error recorded; no fake completed status |
| `TRACE-13` | Low trace sampling | Metric/result counts remain accurate despite missing some spans |

### 13.1. Observation unit tests do not replace trace integration tests

You can use `ObservationRegistry` with a test handler to verify an operation fires observation start/stop and errors. Minimal structural example with Micrometer:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.concurrent.atomic.AtomicInteger;

final class ObservationHarness {
    final ObservationRegistry registry = ObservationRegistry.create();
    final AtomicInteger started = new AtomicInteger();
    final AtomicInteger stopped = new AtomicInteger();

    ObservationHarness() {
        registry.observationConfig().observationHandler(
                new io.micrometer.observation.ObservationHandler<
                        Observation.Context>() {
                    @Override
                    public void onStart(Observation.Context context) {
                        started.incrementAndGet();
                    }

                    @Override
                    public void onStop(Observation.Context context) {
                        stopped.incrementAndGet();
                    }

                    @Override
                    public boolean supportsContext(
                            Observation.Context context) {
                        return true;
                    }
                });
    }
}
```

This is a **test harness for the Observation lifecycle**; it does not set up a tracing backend or verify parent span IDs. After running `Observation.createNotStarted(...).observe(...)` with this registry, you can assert `started=1` and `stopped=1`. Proving the HTTP → ChatClient → advisor → model → tool tree requires an **integration test with a controllable tracing handler/exporter** that checks `traceId`, `spanId`, `parentSpanId`, span names, events, and allowed collected data.

### 13.2. Do not assert all default span names as immutable

Across different Spring AI/Boot versions, default span names and nesting may change. Focus tests on:

- **Your custom business spans** having accurate names and attributes.
- **Causal relationships** remaining unbroken, with tool/retry loops observable.
- **No sensitive data** being exported.
- **Metrics/result store data** being complete and carrying correlation IDs.

For framework-emitted spans, write contract tests pinned to **locked dependency versions**, and update expectations deliberately when upgrading SDKs. Do not break CI simply because a library span name changed while observability semantics remain satisfied.

## 14. Example trace analysis when RAG quality degrades

Suppose a hypothetical experiment compares two prompt versions A and B on the same policy corpus:

| Component | A | B |
|---|---|---|
| Retrieved source IDs | `policy-v2` | `policy-v1`, `policy-v2` |
| Answer | "14 days" | "30 days" |
| Judge groundedness | PASS | Might PASS against stale source |
| Fact checking against authoritative source | PASS | FAIL |
| Model calls | 1 | 1 |
| Retrieval latency | 90 ms | 340 ms |
| Input tokens | 420 | 710 |

**Numbers are illustrative only, not actual measurements.** B's trace shows retrieval fetched an expired source as well, and input tokens increased. How to investigate:

1. Open B's retrieval span; check the `active=true` filter, index/corpus version, and document IDs.
2. Compare against A on the same `caseId` and `datasetVersion`.
3. Inspect the prompt hash/context document IDs recorded in the result store; the stale source may have been injected into the model.
4. If retrieval/filtering is wrong, fix the pipeline/index before merely tweaking prompt wording.
5. Run deterministic tests for metadata filters and live evaluation on golden cases covering old/new sources.
6. Re-compare pass rate, valid coverage, latency, tokens, and estimated cost after the fix, without ignoring ERROR/INVALID from the judge.

If the trace only had a single span "chat took 1.2s", these diagnostic steps would be impossible. If the trace recorded retrieval but did not store **source IDs/version**, it would still be hard to know which documents the model read. That is why we need both a **span tree** and a **structured evaluation artifact**.

### 14.1. When the fault is in the tool, not RAG

A case asks for the status of order `DH-001`. The trace shows:

```text
chat.model.turn-1              result=tool_request
tool.getOrderStatus            result=success
  CLIENT GET /sandbox/orders/{id}
chat.model.turn-2              result=success
```

The trace looks green; however, the golden tool trace expects `orderId=DH-001`, whereas the tool actually received `DH-002`. **Technical success does not guarantee tool correctness.** Compare protected arguments in the result store or use a rule-based validator; the final verdict may be `toolAccuracy=FAIL` even though no HTTP/model span reported an exception.

## 15. Hands-on exercise: building a span tree from scratch

**Context:** A Spring AI application has a `POST /api/answers` endpoint, retrieval from PGvector, a chat model calling the sandbox tool `getOrderStatus`, and an evaluator grading groundedness and fact checking. Use synthetic data:

- `policy-v2`: returns within 14 days.
- `policy-v1`: old 30-day policy, expired.
- `DH-001`: test order currently shipping.
- One unanswerable question with no source to test abstention.

### Part A — Design the trace on paper

1. Draw the tree: HTTP server → `app.ai.answer` → ChatClient → advisor/RAG → model → tool → model.
2. For each span, define its operation, expected parent, start/stop, errors, events, and allowed metadata.
3. Decide which spans Boot/Spring AI emit automatically and which the application adds manually.
4. Separate the HTTP request from the async evaluator job; design span links or correlation.
5. Standardize span names and define what data **must not** enter telemetry.

### Part B — Enable tracing and measure a real flow

1. Add Actuator, tracing bridge, and exporter matching your pinned Spring Boot/Spring AI versions.
2. Run a collector/backend in a controlled dev environment; use high sampling in tests.
3. Send one request without a tool and one request with a tool; open the real traces.
4. Compare parent–child structure against your diagram and update the diagram if the framework nests things differently; only add spans where diagnostic capability is genuinely missing.
5. Measure retrieval latency, model request latency, tool duration, and end-to-end latency; keep scopes distinct.

### Part C — Connect evaluation and trace regressions

1. Run a versioned dataset; store `runId`, `caseId`, `variant`, and prompt/model/index/rubric versions.
2. Store source IDs, tool calls, token usage, estimated cost, and `answerTraceId`/`judgeTraceId`.
3. Grade relevance, groundedness, fact checking, and tool accuracy; report PASS/FAIL/INVALID/ERROR separately.
4. Intentionally seed a stale source or wrong tool arguments to induce a regression; trace the root cause via spans and artifacts.
5. When the judge times out, verify the evaluator reports ERROR even though the HTTP answer may have succeeded; never default to PASS.

### Part D — Test instrumentation quality

1. Use a fake model/tool for deterministic tests and a test exporter in integration tests to verify trace context.
2. Run two cases concurrently; verify trace parents do not mix and there is no shared conversation memory.
3. Simulate 429/503 followed by retry; verify provider HTTP attempt counts and retry events.
4. Inject a fake secret string into a prompt; verify it does not appear in unauthorized trace attributes/exported logs.
5. Ensure that when sampling changes, metric/result counts still reflect all cases accurately.

### Self-check questions

**1. An HTTP request has an `app.ai.answer` span and a `chat.model.call` span, but they belong to two different trace IDs. What could cause this?**  
Context may not be propagating across a thread pool, Reactor, or HTTP client; or the application manually started a new root span instead of a child. Check context propagation and where observations are initialized.

**2. Should we put raw questions, answers, and emails into low-cardinality span tags for easy searching?**  
No. That causes data leaks and massive cardinality; use route, operation, status, and version as stable labels, while detailed data belongs in policy-governed result stores/traces.

**3. The span tree shows the tool request succeeded, yet the answer cites the wrong order ID. Did the trace fail?**  
Not necessarily technically. Compare tool arguments against the golden expected trace; `toolAccuracy=FAIL` can occur even when every HTTP operation succeeded.

**4. A judge runs 10 minutes after the HTTP request finished. Should we keep the HTTP span open for 10 minutes?**  
No. Create a separate evaluation trace and connect it via a span link or `runId/caseId/traceId` in the result store; avoid forcing incorrect parent–child relationships.

**5. The sum of child durations is 2,500 ms, while the parent duration is only 1,600 ms. Is this definitely a tracing bug?**  
No. Child spans can execute concurrently and overlap. Inspect the timeline/critical path rather than summing durations linearly as sequential tasks.

## 16. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Creating a new root span in every service | Broken tree, lost link to HTTP | Preserve current context, create child observations |
| Giving every operation the same span name | Cannot distinguish retrieval, model, or tool | Name spans after meaningful operations |
| Putting raw prompts/user IDs in span names/metric labels | Data exposure, high cardinality | Use stable names and a protected result store |
| Double-instrumenting the same model call | Miscounted calls and latency | Inspect default spans before adding manual wrappers |
| Not instrumenting the tool loop | Cannot see why multiple model turns happened | Measure tool callbacks and link model turns |
| Conflating HTTP latency with model latency | Misdiagnosed bottlenecks | Separate spans by layer and critical path |
| Treating HTTP 200 as groundedness PASS | Missed hallucinations/factuality errors | Record separate evaluator verdicts |
| Not storing source IDs/rubric versions | Cannot trace source of regressions | Use versioned result store and manifest |
| Using trace ID as a Prometheus label | Series explosion | Keep trace ID in spans/logs/result store |
| Not propagating context across async boundaries | Model/tool spawns detached trace roots | Enable compatible context propagation |
| Holding HTTP root span open until batch judge | Inflated durations, wrong hierarchy | Async trace + link/correlation |
| Counting parent and child tokens as separate calls | Double-counted cost | Aggregate usage by invocation/attempt |
| Treating timeout usage as 0 | Underreported cost | Track unknown/estimated/confirmed separately |
| Testing 100% sampling and copying to production | Cost and data volume spike | Differentiate sampling/retention per environment |
| Snapshotting uncontrolled SDK span names | Flaky CI on library upgrades | Write versioned contract tests focused on semantics |

## 17. Key takeaways

- **A span tree** represents causal flow: HTTP → business → ChatClient → advisor/RAG → model → tool → model, depending on actual architecture.
- **Do not assume** Spring AI emits a fixed span structure; inspect built-in observations in your active version before adding custom instrumentation.
- **Micrometer Observation** produces operation spans/metrics when handlers/bridges/exporters are configured; a single Observation does not automatically turn every inner layer into spans.
- **Trace context** must be preserved across thread pools, Reactor, HTTP tools, and internal services; async evaluation can use a separate trace and **span links/correlation**.
- **Do not mix metrics with traces:** metrics use low-cardinality labels; traces/result stores can hold case details under access and sensitive-data controls.
- **Models, retrieval, and tools** need distinct duration/usage boundaries, especially with tool loops, retries, and streaming.
- **Successful HTTP/model spans do not guarantee AI quality**: relevance, groundedness, fact checking, and tool accuracy must be graded with datasets, rubrics, and verified facts.
- **Latency and cost** must have explicit scopes to avoid double-counting child spans or token usage; mark usage unknown on timeouts.
- **Test instrumentation** using fake models/test exporters alongside real integration tests, verifying parent–child hierarchy, errors, context propagation, and security.
- **Version comparisons** must link traces with `runId`, `caseId`, and prompt/model/index/rubric versions to trace regressions back to their root cause.

A properly designed span tree does not merely answer **"where was the request slow?"**, it also reveals **"why did answer quality change?"** when cross-referenced with evaluation results. When HTTP, ChatClient, advisors, models, tools, and judges are connected with clear trace context, engineering teams can pinpoint causes of regressions in relevance/factuality, latency, or cost in Spring AI applications instead of guessing from a single aggregate score.
