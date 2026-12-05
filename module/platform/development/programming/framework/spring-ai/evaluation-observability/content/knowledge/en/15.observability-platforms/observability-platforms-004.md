# Relationships Between Trace, Span, and Active Context in Spring AI Applications

A request to a Spring AI chatbot may pass through several stages: permission checks, RAG document retrieval, prompt assembly, model invocation, tool calling, and answer evaluation. The dashboard reports that the request is slow, yet to know **which stage is slow** and **which calls belong to the same request**, you must understand the exact relationships among a **trace**, a **span**, and the **active context**.

For example, when the `lookupRefundStatus` tool returns `PENDING`, a trace may show that both HTTP and the tool call finished cleanly at the technical layer. That **does not mean** the refund transaction succeeded. A trace describes the execution path; to evaluate the accuracy of "Refund completed", you must cross-check with the authoritative business state.

This lesson belongs to the **Observability Platforms** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating Spring AI quality using datasets, relevance, fact checking, and RAG or tool-calling tests, while measuring metrics, traces, cost, and latency to pinpoint the root cause of regressions across prompt, model, and pipeline versions. In that context, tracing is the tool that **links an evaluation outcome to the execution steps that produced it**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define **trace**, **span**, **span context**, and **active span/scope**, and distinguish them from AI conversation context.
2. Explain **root span – parent span – child span – sibling spans** relationships, and when to use **span links** instead of parent–child links.
3. Understand the difference between a **created span**, **running span**, **active span**, and **ended span**.
4. Use Micrometer `ObservationRegistry`, `Observation.Scope`, and `Tracer` to create activities that can link into a trace.
5. Identify boundaries where context must propagate across HTTP, thread pools, `CompletableFuture`, Reactor, streaming, and message queues.
6. Design traces for ChatClient, ChatModel, retrieval, RAG advisors, tool calling, and evaluation without creating redundant spans.
7. Troubleshoot fragmented traces, wrong parents, missing timings, sampling, and misconceptions between technical traces and quality/business outcomes.

## 2. Foundational Concepts: Trace, Span, and Context

### 2.1. What Is a Trace?

A **Trace** represents a causally linked chain of operations within a task or request. In distributed tracing, multiple processes and services can contribute spans to the same trace if they propagate context properly.

For example, a user asks: "Am I still eligible for a refund on order ORD-1042?":

```text
Trace T-100
  HTTP POST /chat
  |-- Authorization check
  |-- RAG retrieval
  |    |-- Vector search
  |    '-- Filter by policy version
  |-- ChatClient / ChatModel
  |    '-- Tool lookupRefundStatus
  |         '-- HTTP call to refund service
  '-- Answer validation / evaluation
```

This diagram is an **illustrative model**. In practice, the order and hierarchy may differ: a RAG advisor may execute inside ChatClient, tools may be called in a model–tool loop, and evaluation may run off the user-facing response path.

### 2.2. What Is a Span?

A **Span** represents an operation with start/end timestamps, a name, attributes, status, and relationships to other spans. A span typically has:

| Attribute | Meaning | Example |
|---|---|---|
| `traceId` | ID of the entire trace. | Same value across all spans in T-100. |
| `spanId` | Unique ID of the span. | S-3 for the retriever call. |
| `parentSpanId` | ID of the parent span, if any. | S-1, the request span. |
| `name` | The observed operation. | `app.ai.rag.retrieval`. |
| `startTime`/`endTime` | Operation timestamps. | 10:00:00.200 to 10:00:00.480. |
| `attributes` | Standardized metadata about the operation. | `feature=policy-qa`, `outcome=success`. |
| `events` | Milestones inside the span. | `retry.started`. |
| `status` | Span status per tracer semantics. | OK, ERROR, or unset status. |
| `links` | Links to other span contexts, not parent–child. | Processing a batch containing multiple messages. |

Attribute names and whether they are exported depend on the tracing backend and semantic conventions of the version in use. In OpenTelemetry, a span that has called `end` is not considered still running merely because it remains visible in the trace UI.

### 2.3. What Is Span Context?

**Span context** is the set of identifying information needed to recognize a span within a trace, including trace ID, span ID, trace flags, and system-specific propagation state. It can be **propagated across process boundaries** so the receiving side can create related spans.

A context propagated to another service **is not the full span content**: it does not carry duration, all logs, prompts, or RAG document contents. It is metadata used to establish correlation between operations.

### 2.4. What Is Active Context?

The **active context** is the context designated as *current* within an execution scope. It allows an operation started later to know "who is the current parent span/observation?" without manually passing IDs through every function.

Easily confused terms:

- **Span exists:** the span object has been created.
- **Span started:** the execution start timestamp has been recorded.
- **Span is active/in scope:** its context is set as current within that execution region.
- **Span ended:** end/stop has been called to mark completion.

**A span can be started without being the active span.** Thus, merely creating span S-2 does not guarantee subsequently created spans will adopt S-2 as their parent.

### 2.5. Tracing Context Is Not RAG Context

| Concept | Contents | Role |
|---|---|---|
| **Trace/span context** | Trace ID, span ID, flags, propagation state. | Correlates technical operations. |
| **Active execution context** | Values currently active in the thread/reactive execution. | Lets child operations see the current parent/correlation. |
| **Conversation context** | Chat history, related Q&A turns. | Helps the model understand entities and user intent. |
| **RAG context** | Retrieved document chunks placed into the prompt. | Serves as evidence for the answer. |
| **Business context** | Access permissions, order ID, transaction status, tenant. | Makes authoritative business decisions. |

Do not stuff RAG documents or private data into trace context just to "have full context". These are concepts with different functions and levels of trustworthiness.

## 3. A Trace Is a Set of Related Spans, Not One "Big Span"

### 3.1. Root Span, Parent, Child, and Sibling

A **root span** has no identified parent span within the trace under inspection. A child span has `parentSpanId` pointing to its parent span; two spans sharing the same parent are *siblings*.

```mermaid
flowchart TD
    ROOT["HTTP /chat — span S1"] --> AUTH["Authorization — S2"]
    ROOT --> RAG["RAG retrieval — S3"]
    RAG --> VEC["Vector search — S4"]
    RAG --> FILTER["Source filter — S5"]
    ROOT --> MODEL["ChatModel — S6"]
    MODEL --> TOOL["lookupRefundStatus — S7"]
    ROOT --> EVAL["Answer evaluation — S8"]
```

In the example, S4 and S5 are both children of S3. S3, S6, and S8 are siblings under S1. These boundaries are only accurate when the application's instrumentation creates those relationships; they cannot be inferred from class names or call stacks if context is not propagated.

### 3.2. Two Spans in the Same Trace Are Not Necessarily Parent–Child

A trace can include parallel spans and siblings. Sharing `traceId` shows they belong to one flow, yet **is not enough to claim A called B**. To understand execution relationships, inspect `parentSpanId`, span links, and timestamps.

### 3.3. Trace ID Does Not Mean Transaction ID

A business operation can outlive an HTTP request. For example:

```text
Trace T1: User submits a data export request.
            -> Backend records job EXP-23 = QUEUED.

Trace T2: Worker picks up job EXP-23 after some time.
            -> Exports file.

Trace T3: User checks status of EXP-23.
            -> Backend returns SUCCEEDED.
```

All three traces may relate to one `operationId=EXP-23`, yet **do not have to share the same traceId**. Never replace a long-lived transaction ID or correlation ID with a single request's trace ID.

## 4. Span Lifecycle and Active Context

### 4.1. "Running" Differs from "Active"

Consider this timeline:

```text
Time A  Create span S1.
Time B  Start S1; S1 is running.
Time C  Open scope for S1; S1 becomes current.
Time D  Create/start span S2 inside S1's scope.
Time E  Open scope for S2; S2 becomes current.
Time F  Close scope for S2; current reverts to S1.
Time G  Stop S2.
Time H  Close scope for S1; current reverts to the previous context.
Time I  Stop S1.
```

This is a valid sequence when managing scope and lifecycle separately. Depending on the API/implementation, you may close scope then stop, but **you must consider the exact span of work actually being measured** and avoid using an ended context. A scope can be opened and closed multiple times for the same activity in specific cases; a span's lifecycle remains a single start–end cycle.

### 4.2. "Current Span" Belongs to an Execution Scope

In synchronous applications, tracing context is typically managed via a mechanism like a thread-local scope. When a function call executes on the same thread inside a parent scope, child instrumentation can see the current span to assign the parent link.

When exiting a scope:

- The previous current context must be restored.
- New operations no longer automatically take S1 as parent.
- S1 may remain unstopped if code intentionally lets it continue outside the scope.

**Closing a scope does not delete the span from the trace or erase metric data.**

### 4.3. A Span Can Start Independently Without Being Active

A tracer can create/start a span and hold a reference, yet if it is not placed into scope, a child span created afterward may pick up a different parent. This is a frequent cause of **orphan spans** or trace trees that do not match the call hierarchy.

In an application using Micrometer Observation, let `Observation.Scope` and configured handlers manage the current observation/tracing span consistently, rather than manually creating spans in one place and mutating context elsewhere.

## 5. Micrometer Observation: From Scope to Span Tree

Micrometer Observation abstracts an activity's lifecycle. When `ObservationRegistry` has a tracing handler and Micrometer `Tracer` is wired through an appropriate bridge, the handler can create and manage the corresponding spans.

```mermaid
flowchart TD
    CODE["Java method"] --> OBS["Observation.createNotStarted"]
    OBS --> START["Observation.start"]
    START --> SCOPE["Observation.openScope"]
    SCOPE --> CHILD["Nested Observation"]
    CHILD --> ENDCH["Child closeScope + stop"]
    ENDCH --> CLOSE["Parent closeScope"]
    CLOSE --> STOP["Parent stop"]
    START -. "handler" .-> TRACER["Tracing handler → Micrometer Tracer"]
    TRACER --> BACKEND["Bridge → exporter → tracing backend"]
```

**Important condition:** creating an Observation does not automatically guarantee spans appear in the backend. Working handlers, tracer/bridge, exporter, sampling, and context propagation are all required.

### 5.1. Java Example: Parent and Child Observations

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.Objects;
import java.util.function.Supplier;

public final class ObservedRagWorkflow {

    public interface Retriever {
        String retrieveAuthorizedContext(String question);
    }

    public interface AnswerGenerator {
        String generate(String question, String context);
    }

    private final ObservationRegistry registry;
    private final Retriever retriever;
    private final AnswerGenerator generator;

    public ObservedRagWorkflow(
        ObservationRegistry registry,
        Retriever retriever,
        AnswerGenerator generator
    ) {
        this.registry = Objects.requireNonNull(registry);
        this.retriever = Objects.requireNonNull(retriever);
        this.generator = Objects.requireNonNull(generator);
    }

    public String answer(String question) {
        return Observation
            .createNotStarted("app.ai.rag.request", registry)
            .lowCardinalityKeyValue("feature", "policy-qa")
            .observe(() -> {
                String context = step(
                    "app.ai.rag.retrieval",
                    () -> retriever.retrieveAuthorizedContext(question)
                );

                if (context == null || context.isBlank()) {
                    return "Not enough documents to answer reliably.";
                }

                return step(
                    "app.ai.rag.generation",
                    () -> generator.generate(question, context)
                );
            });
    }

    private <T> T step(String name, Supplier<T> action) {
        return Observation
            .createNotStarted(name, registry)
            .lowCardinalityKeyValue("feature", "policy-qa")
            .observe(action);
    }
}
```

The `Retriever` and `AnswerGenerator` interfaces are **hypothetical domain types**, not default Spring AI APIs. Nesting in the code enables the tracing handler to form parent–child spans given the right registry and active context. The code does not yet perform fact checking or correctness evaluation; separate components are needed for that.

### 5.2. Java Example: Manual Scope, Event, and Error Management

When you need to record a milestone inside an operation:

```java
Observation observation = Observation
    .createNotStarted("app.ai.rag.retrieval", registry)
    .lowCardinalityKeyValue("feature", "policy-qa")
    .start();

try (Observation.Scope scope = observation.openScope()) {
    observation.event(Observation.Event.of("retrieval.started"));
    String context = retrieveAuthorizedDocuments(question);
    observation.event(Observation.Event.of("retrieval.completed"));
    return context;
}
catch (RuntimeException ex) {
    observation.error(ex);
    throw ex;
}
finally {
    observation.stop();
}
```

`retrieveAuthorizedDocuments` here is a custom-implemented function. `observation.error(ex)` notifies handlers of the technical failure; do not "swallow" the exception or turn it into a successful retrieval result. `Scope.close()` is invoked by `try-with-resources`; `stop()` runs in `finally` even on failure.

### 5.3. When Should You Not Create a New Span?

Not every Java method needs a span. If Spring AI or the HTTP client already creates a span for a ChatModel/tool call, adding a custom span for the exact same boundary can cause:

- Duplicate stage names and noisy traces.
- Misleadingly inflated perceived total time from summing nested spans.
- Wasted CPU, exporter bandwidth, and storage.
- Higher sampling/retention costs.

Instrument **boundaries that aid diagnosis**, such as the overall workflow, permission-filtered retrieval, fact checking, and tool outcome verification—without duplicating an already adequately observed operation.

## 6. W3C Trace Context: Propagating Relationships Over HTTP

An HTTP request from service A to B does not carry A's `Span` object directly. Instead, the tracing library can **inject** span context into headers on the caller side and **extract** it on the receiver side.

W3C Trace Context defines headers such as `traceparent` and `tracestate`. A **syntactic** example of `traceparent`:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

| Part | Meaning |
|---|---|
| Leading `00` | Traceparent format version. |
| Next 32 hex chars | Trace ID (16 bytes). |
| Next 16 hex chars | Parent ID/span ID (8 bytes). |
| Trailing `01` | Trace flags, including the sampled flag by convention. |

This is only a format illustration. **The sampled flag does not guarantee the span was successfully exported**: that also depends on sampling strategy, SDK, collector, and backend.

### 6.1. Propagation Diagram

```mermaid
sequenceDiagram
    participant API as Spring AI API
    participant HTTP as HTTP client
    participant TOOL as Tool service
    participant DB as Database
    API->>API: Active span S1 (trace T)
    API->>HTTP: Create client span S2
    HTTP->>TOOL: Send S2's traceparent
    TOOL->>TOOL: Extract context and create server span S3
    TOOL->>DB: Execute query in S3 scope
    DB-->>TOOL: Result
    TOOL-->>API: Tool response
    API->>API: Evaluate answer and finish request
```

If both services have compatible instrumentation and propagation is active, S3 can become a child of S2 within the same trace T. If the client fails to inject, the receiver fails to extract, or the systems use incompatible propagation formats, **two separate traces** may appear.

### 6.2. Never Trust Trace Headers as Access Permissions

Trace context arriving from an external request is **observability metadata**, not user authentication evidence. A malicious caller can send forged headers or arbitrary baggage. Never use trace ID, baggage, or parent ID to decide whether someone may view an order, call a tool, or access RAG documents.

Authentication and authorization must be enforced by application mechanisms. Never place passwords, login tokens, raw prompts, or sensitive data inside trace headers or baggage.

### 6.3. Baggage Differs from Span Attributes

**Baggage** can carry selected key-values across service boundaries according to propagation configuration. **Span attributes** are metadata attached to a specific span. They do not share the same semantics, and baggage can travel farther than intended.

Do not use baggage to broadcast full `conversationHistory`, `retrievedDocuments`, or PII. If a small correlation field is truly required, weigh allowlist policies, security risks, and propagation overhead.

## 7. Parent–Child vs. Span Link: Choosing the Right Relationship

### 7.1. Parent–Child: One Operation Nested Inside Another

When an API service synchronously calls a retriever or model, the retriever/model span can be a child of the request. This relationship helps reveal the **critical path** and latency causes.

```text
HTTP request S1
  |-- Retrieval S2
  '-- ChatModel S3
       '-- Tool HTTP call S4
```

### 7.2. Span Links: Related Activities Without a Single Tree

A batch worker may process 20 messages, each emitted from a different request/trace. Forcing all messages to be parents of a single span is impossible or semantically wrong.

A **Span link** connects to other span contexts **without defining a parent–child relationship**. It is useful for:

- Batch consumers processing multiple messages.
- An operation triggered by multiple upstream sources.
- Async workflows spanning multiple trace/transaction boundaries.
- Fan-in after multiple tasks with no single clear parent.

```mermaid
flowchart LR
    A["Request A, trace TA"] --> EA["Event A"]
    B["Request B, trace TB"] --> EB["Event B"]
    EA -. "span link" .-> WORK["Batch processor span, trace TC"]
    EB -. "span link" .-> WORK
```

Although links connect traces, they **do not merge all spans into one trace ID**. Link visibility and UI rendering depend on the backend/tracer.

### 7.3. Do Not Force All Async Processing into One Trace

For jobs running for hours, one giant trace may be unsuitable for retention, sampling, and querying. Use a stable **operationId** to track the business workflow and **span links or correlation logs** when connecting technical traces.

## 8. Active Context Across Thread Switches and Async Execution

When running on the same thread within an active scope, tracing integrations can retrieve the current span from the execution context. When code switches threads, however, the current context does not carry over automatically.

### 8.1. The Problem with `CompletableFuture`

```java
Observation parent = Observation
    .createNotStarted("app.ai.request", registry)
    .start();

try (Observation.Scope scope = parent.openScope()) {
    CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> retrieveDocuments());
    return future.join();
}
finally {
    parent.stop();
}
```

**Risk point:** `supplyAsync` may execute on a different pool/thread without carrying the current observation/span. Spans created inside `retrieveDocuments()` may become roots of a new trace or lack correlation. This example also lacks exception/error handling; do not copy it as-is into production.

### 8.2. Context Propagation Mechanism

Micrometer Context Propagation provides concepts like `ContextSnapshot` and `ContextSnapshotFactory` to **capture** the current context and **restore** it on work handed off to an executor. Illustrative example using the common API:

```java
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

ContextSnapshot snapshot = ContextSnapshotFactory
    .builder()
    .build()
    .captureAll();

CompletableFuture<String> future =
    CompletableFuture.supplyAsync(
        snapshot.wrap(() -> retrieveAuthorizedDocuments(question)),
        executor
    );
```

This illustration requires **appropriate ThreadLocalAccessor/context handlers to be registered**, and the `wrap`/factory APIs to match the Micrometer Context Propagation version in use. Adding this snippet alone will not propagate all tracing context if the integration pieces are incomplete.

**Capture while the parent scope is active**, apply the snapshot to child work, and ensure the parent lifecycle reflects the actual request. If the parent stops too early while child work is still running, traces and durations can become hard to interpret.

### 8.3. Executor, `@Async`, and TaskDecorator

In Spring, you can use an executor configured with propagation or a `TaskDecorator` compatible with your observability setup. Exact configuration depends on Spring Boot, Micrometer, and your runtime environment. Do not merely pass an MDC `traceId` string: MDC helps log correlation, yet **is insufficient for the tracer to establish the right parent span**.

### 8.4. Reactor and Reactive Context

Reactor has its own `Context` mechanism; operators on a reactive stream may hop threads multiple times. Integrate Micrometer Context Propagation with Reactor according to your version.

A common mistake:

```text
Create Flux at time A
Observation.stop() immediately at A
Subscriber receives first token at B
Stream completes at C
```

If you want to measure total stream latency, the observation must span **the actual execution time while the subscriber runs** until the terminal signal (complete/error/cancel per your metric definition), not just the call creating the publisher.

## 9. Spring AI Traces: ChatClient, ChatModel, RAG, and Tools

Spring AI integrates observability through the Spring/Micrometer ecosystem for instrumented components. Depending on version, provider, and configuration, observations may exist for `ChatClient`, `ChatModel`, embeddings, vector stores, advisors, and tool calling. **Do not assume every component automatically creates spans or uses identical observation names across all versions.**

### 9.1. Diagram of a Typical Pipeline

```mermaid
flowchart TD
    HTTP["HTTP request observation"] --> APP["app.ai.rag.request (custom)"]
    APP --> RET["Retrieval / vector search"]
    APP --> CLIENT["ChatClient / advisor chain"]
    CLIENT --> MODEL["ChatModel invocation"]
    MODEL --> TOOL["Tool invocation (if any)"]
    TOOL --> REMOTE["Backend service HTTP call"]
    APP --> VERIFY["Answer / tool-result validation"]
    APP --> EVAL["Quality evaluation (custom)"]
```

This is a **logical diagram for designing instrumentation**. In a real application, advisor retrieval may be a child of ChatClient rather than directly under `app.ai.rag.request`; a model may iterate through multiple tool-calling rounds; an evaluator may run offline after the response is sent. Only the tracing backend reveals actual relationships.

### 9.2. Span Names, Key-Values, and Semantic Conventions

When creating custom observations, define:

```text
Operation name : app.ai.rag.retrieval
Low-card tags : feature=policy-qa, outcome=success, pipeline.version=v3
High-card data: evaluationCaseId=rag-14, documentId=doc-42 (if permitted)
```

These names are **custom application conventions**. If a Spring AI component already provides versioned semantic conventions, prefer them to avoid creating two different names for the same operation.

**Low cardinality** suits metric labels because the value set is bounded. **High cardinality** fields such as `requestId`, `traceId`, `orderId`, or `caseId` should live in access-controlled traces/logs/evaluation stores, never as metric tags.

### 9.3. Technical Traces Are Not Messages Sent to the Model

Trace IDs, span IDs, durations, and span statuses are telemetry, **not evidence proving a claim**. For RAG, store **used context/source IDs** and gold evidence separately; for tools, store **verified backend results**.

Example:

```json
{
  "traceId": "T-100",
  "spanName": "spring.ai.tool",
  "technicalStatus": "OK",
  "toolName": "cancelBooking",
  "verifiedToolStatus": "FAILED",
  "assistantClaim": "Cancelled successfully",
  "toolResultConsistency": "FAIL"
}
```

An `OK` span does not override a business `FAILED`. Proper evaluation must record a **false success** error instead of rewarding the model simply because the HTTP call threw no exception.

## 10. Accessing the Active Span via Micrometer Tracer

When the tracing bridge and handlers are configured, `Tracer` lets you read the current active span if present:

```java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class EvaluationTraceLog {
    private static final Logger log =
        LoggerFactory.getLogger(EvaluationTraceLog.class);
    private final Tracer tracer;

    public EvaluationTraceLog(Tracer tracer) {
        this.tracer = tracer;
    }

    public void recordVerdict(String criterion, String verdict) {
        Span span = tracer.currentSpan();
        if (span == null) {
            log.info("criterion={}, verdict={}, tracing=unavailable",
                criterion, verdict);
            return;
        }
        log.info("criterion={}, verdict={}, traceId={}, spanId={}",
            criterion, verdict,
            span.context().traceId(), span.context().spanId());
    }
}
```

`currentSpan() == null` does not prove no request happened. A scope may not be open, a tracing handler may be missing, there may be no active span in the current execution context, or configuration/sampling differs. **Never generate a fake traceId to pretend correlation exists.**

In Spring Boot with logging correlation configured, trace/span IDs can be populated into MDC automatically. When using MDC, avoid duplicating the same fields in log messages and check context across async execution.

## 11. Latency: Reading a Trace Tree Without Mis-Summing Time

### 11.1. Total Duration Differs from the Sum of Span Durations

Suppose:

```text
Request S1:    0 ms ------------------------------ 1800 ms
Retrieval S2: 50 ms ----- 350 ms
ChatModel S3: 400 ms ------------------ 1500 ms
Tool S4:      700 ms ------- 1200 ms (nested in S3)
Evaluator S5: 1530 ms --- 1740 ms
```

Summing 1,800 + 300 + 1,100 + 500 + 210 = 3,910 ms is **wrong**: several spans are nested intervals. Total request time remains roughly 1,800 ms in this example; per-stage cost/resources must be analyzed according to actual concurrency.

### 11.2. "Self Time" and Critical Path

- **Span duration:** from the start to the end of a span.
- **Self time/exclusive time:** time not spent in child operations, if calculated appropriately by the backend.
- **Critical path:** the chain of operations governing total completion time, especially critical when work runs in parallel.

If two tool calls run in parallel taking 700 ms and 900 ms, summing them to 1,600 ms does not reflect user wait latency; the critical path is closer to the slower branch plus overhead.

### 11.3. Request p95 Is Not the Sum of Per-Step p95 Values

\[
\operatorname{p95}(L_{\mathrm{request}})
\neq \operatorname{p95}(L_{\mathrm{retrieval}})
+\operatorname{p95}(L_{\mathrm{model}})
+\operatorname{p95}(L_{\mathrm{tool}})
\]

Percentiles can come from different requests, and stages can overlap. You need an end-to-end metric with sufficient samples to compute request p95, using traces to inspect specific examples and dominant spans.

### 11.4. TTFT with Streaming

For streaming chat, measure separately:

- **Time to first token/first chunk:** when the user first sees output.
- **Time to stream completion:** when the full result finishes emitting.
- **End-to-end latency:** per the defined API boundary, including mandatory stages.

A span around `.stream()` may fail to measure full stream duration if it ends before subscribe/terminal events. Use instrumentation compatible with Reactor/the streaming provider.

## 12. Sampling, Sensitive Data, and Observability Reliability

### 12.1. Head Sampling vs. Tail Sampling

**Head sampling** typically makes the sampling decision when a request/trace starts. **Tail sampling** can inspect signals after more spans arrive, e.g., prioritizing slow/failed traces. Tail sampling capability depends on collectors/backends and deployment configuration.

Implications:

- Missing a trace **does not prove the operation never happened**.
- Recorded traces are not statistically representative of overall traffic if biased toward errors/slow cases.
- Do not use sampled trace counts as the raw denominator for error rates without knowing the sampling probability.
- For SLO metrics, prefer counting/timing over the full target traffic independently of span storage.

### 12.2. Tracing Context and Security

Never store passwords, tokens, OTPs, PII, raw prompts, or full internal documents inside span attributes/baggage. Fields holding raw RAG context or tool arguments can be broadly collected and shipped externally if configuration is uncontrolled.

Recommended practices:

1. Allow the retriever to return only authorized documents before passing context to the model.
2. Use non-sensitive metadata: operation type, bounded tool names, standardized errors.
3. Store case/source IDs in access-controlled stores; redact when necessary.
4. Apply retention/sampling aligned with investigation goals and data policies.
5. Keep high-cardinality IDs out of metric labels even when valid in trace attributes.

### 12.3. Context Propagation Is Not Authorization

Trace context only establishes technical correlation; it does not prove a caller is allowed to view a document or execute `cancelBooking`. **Authorization must be checked inside the backend/tool handler**, never inferred from traceId, baggage, or span attributes.

## 13. Linking Traces to Spring AI Quality Evaluation

A trace is useful for **root cause analysis**, but does not evaluate relevance or correctness on its own. Combine:

| Data | Role | Example |
|---|---|---|
| **Traces/spans** | Identify stages, durations, technical errors, and correlation. | RAG retrieval 350 ms, ChatModel 1,200 ms. |
| **Metrics** | Compute trends, rates, percentiles, and alerts. | p95 rising, high tool timeout rate. |
| **Evaluation records** | Score against datasets/rubrics and explain failed claims. | Groundedness FAIL, unsupported claim. |
| **RAG evidence** | Verify documents/chunks used and source validity. | `doc-42#section-3`, corpus v4. |
| **Tool outcomes** | Establish authoritative operation state. | `bookingStatus=FAILED`, operation ID CXL-501. |
| **Business events** | Prove a business state transition when emitted by backend contract. | `RefundCompleted`. |

### 13.1. Example Correlated Evaluation Storage Schema

```json
{
  "evaluationRunId": "run-2026-11-27",
  "caseId": "refund-014",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "promptVersion": "support-v4",
  "modelId": "chat-model-b",
  "pipelineVersion": "rag-v3",
  "corpusVersion": "policy-2026-11",
  "usedSourceIds": ["policy-v3#refund"],
  "retrievalOutcome": "SUCCESS",
  "toolOutcome": "PENDING",
  "answer": "Refund completed successfully.",
  "toolResultConsistency": "FAIL",
  "groundedness": "NOT_EVALUATED",
  "evaluationExecution": "SUCCESS"
}
```

This is a **proposed custom schema**, not an auto-generated Micrometer/Spring AI format. In practice, storing answers and business metadata must enforce access control, PII redaction, and retention. Never put `caseId`, `traceId`, or source IDs into **metric labels**.

### 13.2. Separating Three Types of "Success"

```text
Technical status : ChatModel/tool span completed without exception
Quality verdict  : Whether the answer passed groundedness/relevance
Business outcome : Whether the actual order/booking/transaction completed
```

An HTTP call can receive `200 OK` while the business rejects the request. An evaluator can run cleanly yet return `FAIL`. Never use span status or observation stop to infer quality PASS or task success.

### 13.3. Fields That Need Versioning

When comparing multiple runs, preserve:

- `promptVersion`, `modelId`, `pipelineVersion`.
- `datasetVersion`, `rubricVersion`, `judgeVersion`.
- `corpusVersion`, effective policy, and `usedSourceIds`.
- Tool schema/version, verified operation status.
- Latency, input/output tokens, estimated cost with currency and pricing effective at measurement time.

Trace links technical steps of one execution; **dataset case ID** links the same standardized input across different runs.

## 14. Diagnosing Common Tracing Issues

| Symptom | Possible cause | How to inspect |
|---|---|---|
| One request appears as multiple root traces | Context failed to propagate across HTTP/executor or parent scope inactive. | Check client/server instrumentation, headers, executor, and scope. |
| `traceId` in logs but no spans in backend | Log correlation does not prove exporter works; sampling or export path failure. | Tracer, tracing bridge, collector endpoint, sampling, exporter logs. |
| Child span missing `parentSpanId` | Span created when current context was empty or lost. | Check scope open/close timing and child creation site. |
| Child appears under wrong parent | Leaked scope or context reused across requests/threads. | Check try-with-resources, async propagation, request isolation. |
| Same span name repeats multiple times | Duplicate instrumentation with framework or real retries. | Distinguish duplicate instrumentation from actual call counts. |
| High end-to-end latency but small span sum | Uninstrumented step, queue wait time, or incomplete streaming timing. | Check ingress/egress, async, gaps between spans, and logs. |
| Spans exist yet p95 dashboard mismatches | Sampling, different timer boundaries, incompatible histograms/aggregations. | Reconcile denominators, units, time windows, tags, and boundaries. |
| Model trace OK yet chatbot confirms falsely | Tool result `FAILED/PENDING` misstated as success. | Reconcile backend outcome, tool events, and final answer. |
| Very short span for long streaming response | Measured publisher creation rather than terminal event. | Check reactive subscription and stream lifecycle. |
| Logs appear in different trace after message queue | Missing operationId linkage, trace propagation/tracestate, or span links. | Check producer-consumer context, outbox/event metadata. |

### 14.1. Short Investigation Workflow

1. **Verify spans/Observations are created at the right stages** and start/stop properly.
2. **Verify scope**: was the parent span active when the child span was created?
3. **Check context transition boundaries**: HTTP, thread pools, Reactor, queues.
4. **Check tracing handler/bridge/exporter** and sampling policy.
5. **Cross-check metrics** to distinguish missing traces from nonexistent requests.
6. **Cross-check evidence/verified outcomes** if the issue involves quality or business logic.

Do not blame RAG or the model for a disappearing span when the root cause is broken tracing export.

## 15. Testing Tracing, Active Scope, and Propagation

A solid test suite should span three layers:

- **Unit tests for observation lifecycle:** start/stop, open/close scope, error callback.
- **Integration tests for tracing:** spans are created and linked parent–child within the same request.
- **End-to-end tests:** propagation across HTTP/async and linkage to evaluation records.

### 15.1. Testing Current Observation Within Scope

You can use `ObservationRegistry` to verify current-observation rules at the application level:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import static org.junit.jupiter.api.Assertions.*;

ObservationRegistry registry = ObservationRegistry.create();

Observation parent = Observation
    .createNotStarted("test.parent", registry)
    .start();

assertNull(registry.getCurrentObservation());

try (Observation.Scope outer = parent.openScope()) {
    assertSame(parent, registry.getCurrentObservation());

    Observation child = Observation
        .createNotStarted("test.child", registry)
        .start();

    try (Observation.Scope inner = child.openScope()) {
        assertSame(child, registry.getCurrentObservation());
    }
    finally {
        child.stop();
    }

    assertSame(parent, registry.getCurrentObservation());
}
finally {
    parent.stop();
}

assertNull(registry.getCurrentObservation());
```

This is an **illustrative test pattern** assuming no observation is active before the test; run it in an isolated environment with compatible Micrometer APIs and no pre-existing external context. This test does not yet verify **real spans** in OpenTelemetry/Brave; that requires a tracing handler/exporter test or an in-memory span exporter.

### 15.2. Test Cases for Span Relationships

| Case | Expectation |
|---|---|
| **T1 — Nested synchronous** | Parent request and child retrieval share the same traceId; child has the right parentSpanId. |
| **T2 — Missing scope** | Detects when a span created outside a scope gets a wrong parent or no parent. |
| **T3 — Async with propagation** | Child across an executor preserves context as designed. |
| **T4 — Async without propagation** | Test demonstrates you cannot assume a child joins the parent trace automatically. |
| **T5 — HTTP propagation** | Client span and server span in another service preserve trace context when configured. |
| **T6 — Streaming** | Span covers subscribe through completion/cancellation as required. |
| **T7 — Sampling** | Never treat a missing span as proof a request never ran. |
| **T8 — Tool business failure** | Technical span OK yet `tool-result consistency=FAIL` if the assistant misstates status. |
| **T9 — Multi-message batch** | Span relationships use links when no single parent makes sense. |

Run tests exclusively against **fake backend/tool fixtures**, avoiding real payments, cancellations, or data deletion while verifying tracing.

## 16. Metrics and Traces for Prompt/Model/Pipeline Regressions

Suppose on the same set of 100 RAG cases (hypothetical figures):

| Metric | Baseline A | Candidate B | What to analyze |
|---|---:|---:|---|
| p95 end-to-end | 1.8 s | 2.7 s | Which stage dominates the critical path? |
| p95 retrieval | 270 ms | 275 ms | Is retrieval really the cause? |
| Average input tokens | 2,000 | 5,500 | Did the context/prompt grow longer? |
| Groundedness pass | 94% | 86% | Which claims lack evidence? |
| Tool timeout rate | 2% | 2% | No sign of increase across the set. |
| Estimated cost/request | 0.7 units | 1.1 units | Model usage, judge, rerank, retries. |

Metrics show trends; traces show timing and relationships across stages of a request; evaluation records reveal **which claims are weak** and which sources fail to support them. Do not infer "increased tokens are the sole cause" from correlation alone; also consider model, provider latency, caching, retries, load, and dataset factors.

### 16.1. Proper Comparison

1. Freeze the dataset, gold facts, policy, tool fixtures, and corpus snapshot.
2. Record prompt/model/pipeline/judge versions and run conditions.
3. Verify instrumentation/tracing propagation works so data is not missing due to export issues.
4. Run baseline and candidate under matching load conditions.
5. Check hard gates first: permissions, schema, critical fact errors, and tool status.
6. Among eligible versions, compare relevance, groundedness, latency, tokens, and cost.
7. Open traces for regressed cases; inspect source IDs and tool outcomes.
8. Adjust one component, rerun the holdout set, and monitor during rollout.

### 16.2. Cost Is Not Duration

A trace can show how long ChatModel took, but cannot give exact cost without token usage and pricing tables. When pricing is quoted per 1 million tokens, illustrative estimate:

\[
\operatorname{ModelCost}=
\frac{T_{\mathrm{in}}P_{\mathrm{in}}+T_{\mathrm{out}}P_{\mathrm{out}}}{10^6}
\]

Include embedding, reranker, tool, evaluator, and cached token/tier fees where applicable. For multi-turn tasks, measure **cost per validly resolved task** rather than cost/request alone.

## 17. Practice Exercise

A team uses Spring AI to build an order support chatbot. **Hypothetical** data:

```text
Trace T-301:
  HTTP /chat                  span S1
  RAG retrieval               span S2, parent=S1, 240 ms
  ChatModel                   span S3, parent=S1, 950 ms
  Tool lookupRefundStatus     span S4, parent unknown
  Quality evaluation          span S5, parent=S1, 170 ms

Logs:
  INFO requestId=req-301 traceId=T-301
  WARN tool lookupRefundStatus timeout, operationId=RF-91

Backend:
  operationId=RF-91
  verified status=UNKNOWN

Assistant:
  "I have completed the refund."

Metrics:
  p95 latency increased from 1.8s to 2.9s after prompt change.
  groundedness pass dropped from 94% to 87%.
```

### Questions

1. What span is S1? What relationship do S2/S3/S5 have with S1?
2. If S4 belongs to a different trace, what two technical causes commonly happen?
3. Why does having `traceId` in logs not prove parent context propagated to the tool service?
4. Which facts prove the assistant falsely confirmed an operation?
5. If the tool call runs via `CompletableFuture`, what must be captured/restored?
6. When is a span link needed instead of forcing a single parent span?
7. Propose two metrics and two record types to investigate both latency and quality.
8. Why must you not sum per-span p95 values to infer end-to-end p95?

### Suggested Answers

**1.** S1 is the HTTP request span (the root if there is no upstream parent in the trace); S2, S3, and S5 are child spans of S1 according to the scenario. **2.** Context may be lost when switching threads/executors or not injected/extracted over HTTP. **3.** Logs can print a correlation string in the API while the tool service's tracer still has no knowledge of the parent span.

**4.** The backend has status `UNKNOWN` after a timeout: there is no evidence the refund succeeded. The assistant statement "Refund completed" is inconsistent and must be replaced with a notice that **the status cannot yet be confirmed**. **5.** Capture trace/observation context while the parent scope is active and restore it on the executor/callback using a compatible propagation mechanism.

**6.** Span links suit batches processing multiple messages or tasks triggered by multiple inputs, where no single parent makes sense. **7.** Metrics: end-to-end p95, tool timeout rate, groundedness pass; records: trace spans with correlation IDs, and evaluation cases with gold evidence/verified tool status. **8.** Spans can overlap/run in parallel and per-step p95s come from different requests; end-to-end latency must be measured directly.

## 18. Key Takeaways

A **Trace** is a graph of related spans; a **span** is a named activity with timing and metadata; **active context** determines which parent/correlation information new activities inherit within the current execution scope. **A started span is not necessarily active.** To follow Spring AI across RAG/tool stages, use Micrometer Observation/Tracer with the right lifecycle, propagate context across HTTP and async boundaries, consider span links for fan-in/batches, and watch sampling, security, and streaming semantics. Finally, combine traces with metrics, dataset evaluation, RAG sources, and **verified backend outcomes**: a technically successful span does not prove the answer is accurate or that a tool completed its task.

### References

- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): trace, span, span context, links, and events.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): linking spans across components and services.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate` formats.
- [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): registry and observation lifecycle.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): scope, events, and error recording.
- [Micrometer Tracing — Reference](https://docs.micrometer.io/tracing/reference/index.html): tracer/bridges and span context.
- [Micrometer Context Propagation](https://docs.micrometer.io/context-propagation/reference/): capturing/restoring context across executors and callbacks.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer observations and tracing integration.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observable Spring AI components.
