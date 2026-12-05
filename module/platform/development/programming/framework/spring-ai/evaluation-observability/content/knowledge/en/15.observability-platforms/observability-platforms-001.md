# Distinguishing Logs, Metrics, Traces, and Business Events in Spring AI Application Observability

A customer support chatbot suddenly starts responding slower after a prompt change. The dashboard shows **p95 latency increasing**, yet still cannot answer: is the slowdown in document retrieval, model invocation, tool execution, or quality evaluation? Later, the team discovers the chatbot replied "Refund completed" while the payment system had not confirmed the transaction. This is also a **quality and business outcome** problem, not merely a performance issue.

To investigate properly, you need to know the difference between four types of signals:

- **Log:** a detailed record of what happened or was observed at a specific point in time.
- **Metric:** a measurement that can be aggregated over time to track levels, trends, and alerts.
- **Trace:** a causally linked chain of operations within a single processing flow, helping locate slow steps or failures.
- **Business event:** a meaningful fact in the business domain, such as "refund request received" or "refund transaction completed".

In the **Observability Platforms** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module, these four signals are used to evaluate Spring AI applications based on datasets, relevance, fact checking, RAG flows, and tool calling, while linking quality with metrics, traces, cost, and latency across prompt, model, and pipeline versions.

**Overarching principle:** logs, metrics, and traces help *observe the process*; business events help record *what actually changed or was confirmed in the business*. They complement each other, but do not replace one another.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain logs, metrics, traces, and business events by **data unit, scope, queryability, and purpose**.
2. Distinguish between a trace span, span event, log entry, and domain event; avoid mistaking a technical event for a completed transaction.
3. Design a correlation strategy linking `traceId`, `spanId`, `requestId`, `caseId`, and transaction IDs without increasing metric cardinality.
4. Observe a Spring AI flow consisting of retrieval, prompt assembly, ChatModel, advisors, tools, and evaluators using the appropriate signals.
5. Measure latency, token usage, cost, error rate, and quality evaluation results; use traces/logs to find root causes.
6. Separate **tool invoked** from **business action completed**, especially in cases of timeouts, retries, and asynchronous processing.
7. Organize observability data to protect sensitive information while supporting dashboards, alerts, and regression testing.

## 2. Visualizing the Four Signals Through One Request

A user asks the chatbot:

> "Has my order ORD-1042 been refunded yet? If not, tell me the next step."

The application:

1. Verifies permission to view the order.
2. Uses Spring AI to call `lookupRefundStatus` or retrieve the relevant policy.
3. Receives the transaction status from the backend.
4. Generates an answer, then checks that the status statement matches the source.
5. Sends the answer to the user.

Observing the same processing turn in four ways:

| Signal | Example record | Question it answers best |
|---|---|---|
| **Log** | `WARN refund_lookup_timeout requestId=req-8 tool=lookupRefundStatus` | What happened at a specific point? |
| **Metric** | `app_ai_tool_calls_total{tool="lookupRefundStatus",outcome="timeout"}` increases | How many times did timeouts occur, at what rate, and is it trending upward over time? |
| **Trace** | Span `HTTP → retrieval → ChatModel → tool → evaluator`, tool took 1.4 s | Which step was slow or failed in **this request**? |
| **Business event** | `RefundCompleted(orderId=ORD-1042, operationId=RF-91)` recorded by the authoritative backend | Has the refund transaction actually completed or not? |

If there is **no completion business event** and no final status from the backend, a "tool invoked" log line and a successful trace span are **not enough** for the chatbot to claim "refund completed".

## 3. Log: Detailed Point-in-Time Record

A **Log** is a contextual message or record written while a program runs. A log can describe an error, a routing decision, request statistics, or an evaluation test result.

Example structured log (illustrative values):

```json
{
  "timestamp": "2026-11-27T08:10:25Z",
  "level": "WARN",
  "service": "spring-ai-support",
  "message": "Tool lookup timed out",
  "traceId": "4fae2b...",
  "spanId": "8cd91...",
  "requestId": "req-8",
  "toolName": "lookupRefundStatus",
  "errorType": "TIMEOUT",
  "durationMs": 1400,
  "promptVersion": "support-v3"
}
```

This is a **custom-designed log schema**, not a default JSON format emitted by every Spring AI application. To produce actual JSON logs, you need to configure the appropriate logger/encoder and trace context attachment mechanism.

### 3.1. When Are Logs Useful?

- When you need to know which execution branch a specific error took.
- When you need to inspect authentication failure reasons, retries, or parser outputs.
- When you need to investigate why an evaluation case was graded `FAIL`.
- When you need to link an application error code with a trace and the running version.
- When you need an access-controlled technical audit record, if appropriate.

Logs can be searched by `requestId`, `traceId`, or indexed fields. At very high request volumes, log storage and search costs can be high; you should not rely on logging every prompt/response body for every request.

### 3.2. A Single Log Does Not Tell the Whole Picture

A "ChatModel call completed" line does not tell you the system-wide p95 latency, the weekly failure rate, or whether an order was refunded. It only describes an observation at the time it was written.

Logs can also be dropped, delayed, or emitted multiple times. Do not use "there is a completion log line" as a substitute for reliable transaction status verification.

### 3.3. Log Structure Suited for AI Applications

Recommended fields:

| Group | Suggested fields | Notes |
|---|---|---|
| Technical context | `service`, `environment`, `timestamp`, `level` | Use stable names. |
| Correlation | `traceId`, `spanId`, `requestId` | IDs are only for lookup/correlation, not necessarily the source of truth. |
| AI configuration | `modelId`, `promptVersion`, `pipelineVersion` | Be careful not to turn overly fragmented version IDs into metric labels. |
| RAG | `retrievedCount`, `usedContextCount`, `retrievalStatus` | Do not log raw documents unless necessary. |
| Tool | `toolName`, `toolStatus`, `errorCode`, `durationMs` | Do not automatically treat `toolStatus=200` as business success. |
| Evaluation | `caseId`, `rubricVersion`, `verdict`, `failureReason` | Distinguish evaluator errors from answer errors. |

**Security rule:** do not log API keys, authentication tokens, OTPs, personal data, full contents of confidential documents, or sensitive tool arguments. If content must be stored for quality analysis, use an access-controlled store with a retention period and data masking/redaction procedures.

## 4. Metric: Trends, Distributions, and Alert Thresholds

A **Metric** is a quantitative measurement collected over time. Common types include:

- **Counter:** cumulative count, such as request count, tool errors, or JSON parse errors.
- **Timer/Histogram:** processing time distribution, such as retrieval, ChatModel, or evaluator latency; percentiles can be computed.
- **Gauge:** a value at the time of measurement, such as queued jobs or in-flight requests.
- **Distribution summary:** distribution of measured values, such as chunk count or token count, depending on tooling and instrumentation.

Metrics are suitable for answering questions such as:

- When did p95 latency start increasing?
- Is the error rate on the new model higher than the baseline?
- How many RAG turns found no documents?
- Did cost/request increase after adding a reranker or evaluator?
- What is the groundedness pass rate in the new test set?

### 4.1. Units and Aggregations

Examples of **application-defined** metric names:

```text
app.ai.requests            counter; tags: feature, outcome
app.ai.request.duration    timer; tags: feature, outcome
app.ai.retrieval.duration  timer; tags: pipeline_version
app.ai.tool.calls          counter; tags: tool, outcome
app.ai.evaluation.cases    counter; tags: criterion, verdict
app.ai.tokens              distribution; tags: model, direction
app.ai.estimated.cost      distribution; tags: model, feature
```

Do not confuse illustrative metric names with a default set of names from Spring AI or OpenTelemetry. Instrument names, prefixes, and tags depend on the SDK, library, version, backend, and configuration.

When calculating failure rate:

\[
\operatorname{ToolFailureRate}
= \frac{\text{actual failed tool calls}}
{\text{total tool calls with an evaluable outcome}}
\]

When the denominator sample count is 0, report `N/A`, do not default to 0%. Separate `TIMEOUT`, `CANCELLED`, `BUSINESS_REJECTED`, and `EVALUATION_ERROR` because they have different root causes and remediation actions.

### 4.2. Why Not Look Only at Averages?

Suppose there are 100 requests:

- 95 requests take 0.5 seconds.
- 5 requests take 8 seconds.

The average is:

\[
\frac{95 \times 0.5+5\times 8}{100}=0.875\text{ seconds}.
\]

An average under 1 second can hide a group of very slow requests. You should track percentiles such as p50, p95, and p99, along with request count and observation window. Percentile calculation must be based on distributions/observations aggregated via an appropriate method; **do not average per-instance p95 values** to derive a system-wide p95.

### 4.3. Cardinality: The Major Risk of Metric Labels

Metric labels/tags fit values with a bounded set:

```text
tool_name = lookupOrder | cancelBooking | searchPolicies
outcome   = success | error | timeout
feature   = customer-support | internal-rag
```

Avoid attaching values that can grow nearly unbounded:

```text
orderId
userId
rawQuestion
traceId
operationId
fullSourceUrl
```

Because each tag combination creates a new time series, putting millions of order IDs into metric labels can cause cardinality explosion, increase memory/cost, and degrade the metrics system. Those IDs belong in logs, traces, or appropriately access-controlled event stores.

## 5. Trace: The Path of a Processing Turn

A **Distributed trace** links related operations within a request. Each operation is typically represented by a **span** with start/end timestamps, parent-child relationships, and attributes.

Example RAG chatbot flow:

```mermaid
flowchart TD
    A["HTTP /chat  traceId=T-100"] --> B["RAG retrieval  280 ms"]
    A --> C["Prompt assembly  35 ms"]
    A --> D["ChatModel  870 ms"]
    D --> E["Tool lookupRefundStatus  1400 ms"]
    A --> F["Quality evaluator  210 ms"]
    F --> G["Final response"]
```

The diagram illustrates possible stages; actual span relationships must follow the exact order and orchestration model of the application. Not every step in RAG automatically creates a span if instrumentation is missing.

### 5.1. How Does a Trace Differ from a Log and a Metric?

A metric can say "p95 tool latency increased", but does not indicate **which request** was slow. A trace shows that request `T-100` went through a tool call that took 1.4 seconds. Logs belonging to the corresponding span may contain the specific error code or investigative context.

A trace typically has:

- `traceId`: identifier for the entire related flow.
- `spanId`: identifier for a unit of work.
- `parentSpanId`: hierarchical link when a parent-child relationship exists.
- `start/end/duration`, `status`, `attributes`.
- Optionally **span events** (milestones inside a span) and **span links** (linking contexts not in a parent-child relationship).

**A span event is not synonymous with a business event.** A span event like "retry started" is a telemetry milestone. A business event like "RefundCompleted" is an event in the business domain, requiring reliable semantics and an authoritative emitter.

### 5.2. Trace Context Across Services and Queues

When ChatClient calls a tool service over HTTP, trace context can be propagated via headers (e.g., W3C Trace Context when using OpenTelemetry). For asynchronous steps across queues, appropriate propagation mechanisms or span links are required. If context is not propagated, a request may appear as fragmented, disconnected traces.

Do not stuff trace IDs into business payloads as a replacement for standard propagation mechanisms. Conversely, a **business operation ID** needs to be stable and meaningful for reconciling transaction state, even when a task spans multiple distinct traces.

### 5.3. A "Successful" Trace Does Not Mean the Task Succeeded

If a tool span finishes without throwing an exception, that may only prove the call completed at the technical layer. The backend can still return:

```json
{
  "operationId": "RF-91",
  "status": "REJECTED",
  "reasonCode": "PROMOTION_NOT_ELIGIBLE"
}
```

In that case:

- **Technical call:** May succeed because a valid response was received.
- **Business outcome:** The refund request was rejected per policy.
- **Assistant answer:** Must reflect `REJECTED`, not say "Refund completed".

This is why both **technical outcome** and **verified business outcome** must be observed.

## 6. Business Events: Meaningful Facts for the System

A **Business event** records something meaningful in the business domain that occurred or was confirmed under a specific contract. For example:

- `RefundRequested`: a refund request has been recorded.
- `RefundApproved`: the request was approved according to business rules.
- `RefundCompleted`: the backend confirmed the refund transaction has completed.
- `BookingCancellationRejected`: a booking cancellation request was rejected.
- `SupportCaseResolved`: a support case was closed according to business state.

Unlike diagnostic logs, a business event typically has a **stable structure, event ID, subject, object, timestamp, status, schema version, and duplicate-handling rules**. It can be published via an event bus or stored in an outbox/event store and consumed by multiple services.

### 6.1. Example Event Payload

```json
{
  "eventId": "evt-62",
  "eventType": "RefundCompleted",
  "schemaVersion": "1",
  "aggregateId": "ORD-1042",
  "operationId": "RF-91",
  "occurredAt": "2026-11-27T08:10:25Z",
  "actorType": "refund-service",
  "outcome": "SUCCEEDED",
  "policyVersion": "refund-policy-v3",
  "correlationId": "support-conversation-52"
}
```

This is an **illustrative contract designed by the application system itself**. It is not a default Spring AI event or schema. Only emit `RefundCompleted` when the transaction-owning component is authorized to confirm **completion**, not when the model "predicts it might complete".

### 6.2. How Does a Business Event Differ from a Log Line?

| Characteristic | Technical log | Business event |
|---|---|---|
| Primary purpose | Diagnosing/recording program execution progress. | Representing a business fact or state transition. |
| Data contract | Can be flexible depending on log level and app version. | Should be explicitly versioned, with stable consumers and semantics. |
| Reliability | May be sampled, dropped, or changed by log level. | Requires appropriate delivery/durable storage mechanisms when used for business integration. |
| Example | "Called refund API" | "RefundCompleted" after confirmation. |
| Consequence | Typically used for observation. | Can trigger system updates, notifications, and reconciliation. |

**Not every business event needs to go through a message broker.** It can be stored in a database or emitted internally, but if other services depend on it, requirements for durability, ordering, duplicates, and recovery must be clearly defined.

### 6.3. Transactional Outbox and Event Publishing

A common bug: the database write succeeds but publishing the message fails, or the message is published before the database transaction rolls back. If an event must reflect committed state changes, a **transactional outbox** is one option: write the business state change and the outbox record in the same transaction, then forward the message to the broker via a separate worker.

Even with an outbox, consumers typically must **handle duplicates safely**: *at-least-once delivery* models can redeliver events. Use `eventId`/`operationId` and idempotent processing per contract. Do not claim "end-to-end exactly-once" merely because a broker technology has a deduplication mechanism at one layer.

### 6.4. Business Events as a Bridge to AI Quality

In an action-taking chatbot, the `task_success_rate` metric should not rely solely on the assistant generating "I have completed it". It should draw evidence from **authoritative state or business events**. For example:

```text
question: "Cancel booking BK-102"
assistant_claimed_status: SUCCEEDED
verified_business_status: FAILED

tool_result_consistency: FAIL
task_success: false
```

As a result, evaluation can accurately score **tool-result consistency** and **task success**, rather than only grading phrasing.

## 7. Summary Comparison Table of the Four Signals

| Aspect | Log | Metric | Trace | Business event |
|---|---|---|---|---|
| Primary unit | Record at a point in time. | Value or distribution over time. | Trace/span of an execution flow. | Event defined by business concepts. |
| Answers best | "What happened?" | "How many, what is the trend?" | "Why was this request slow / which step failed?" | "Which business state/action occurred?" |
| Common queries | By time, log level, ID, error code. | By time, aggregation, and labels. | By trace ID, span, duration, and attributes. | By aggregate ID, event type, operation ID, timestamp. |
| Detail level | Can be very detailed. | Aggregated, low-dimensional with controlled cardinality. | Detailed along the path, though subject to sampling. | Detailed according to the business contract. |
| Durability | Depends on log pipeline. | Depends on monitoring system and retention. | Depends on sampling/exporter/retention. | Depends on business requirements and event system. |
| Source of truth for transactions | Not by default. | No. | No. | Yes, if emitted by an authoritative backend with a state-confirming contract. |
| Storage system | Log backend. | Time-series monitoring backend. | Distributed tracing backend. | DB/outbox/event bus/warehouse. |

A business event can **be turned into a log, metric, or span event for observation**; however, that derived telemetry record should not be used in reverse as authoritative evidence for business decisions unless its emitter and integrity are verified.

## 8. Linking the Four Signals: Correlation and Provenance

A practical design needs to link events belonging to the same session or task. However, each ID serves a distinct function:

| ID | Scope | Role |
|---|---|---|
| `traceId` | A linked execution chain for observability. | Find spans/logs of a single processing run. |
| `spanId` | A stage within a trace. | Isolate an error or duration of a specific step. |
| `requestId` | An API/HTTP request or interaction turn. | Correlate application logs and responses. |
| `conversationId` | Multiple conversation turns. | View behavior across multiple requests when permitted. |
| `evaluationRunId` / `caseId` | An evaluation run and a test case. | Compare baseline/candidate on the exact same data sample. |
| `operationId` | An executed business operation. | Look up final status, retry/idempotency, reconciliation. |
| `documentId` / `chunkId` | RAG source document and chunk. | Trace claims back to the evidence used. |

**Do not use a single ID for all purposes.** A trace can be sampled out or finish before an asynchronous task completes. An operation ID needs to live long enough to verify transactions. A case ID enables comparing evaluations even though every run generates a new trace ID.

### 8.1. Example Correlation of a RAG + Tool Case

```mermaid
flowchart TD
    Q["Request req-8 / trace T-100"] --> R["Retriever: doc-policy-v3"]
    R --> M["ChatModel: model-B"]
    M --> T["lookupRefundStatus / operation RF-91"]
    T --> V["Backend: RefundCompleted RF-91"]
    M --> A["Answer: Refund completed"]
    A --> E["Evaluation case-42: consistency PASS"]
    V -. "operationId" .-> E
    Q -. "traceId" .-> E
```

If operation RF-91 does not yet have a completed status, evaluation must treat the statement "Refund completed" as lacking evidence, even if traces and logs show the tool was called.

### 8.2. Distinguishing Event Time and Processing Time

A business event has `occurredAt` (when the business event occurred), which differs from `ingestedAt` (when the system received the data). In distributed systems or reprocessing pipelines, an event may be written to the warehouse later than when it originated. When comparing latency or task success rate by day, agree on whether grouping is by **event time**, **request time**, or **processing time**.

Without making this explicit, a dashboard might report "fewer orders refunded today" simply because a consumer is lagging, not because actual refunds decreased.

## 9. Observing a Spring AI Pipeline

Spring AI provides observability mechanisms built on the Spring/Micrometer ecosystem for many components when properly configured. Depending on the version and provider, capabilities for capturing ChatModel calls, embeddings, vector stores, advisors, or tool callbacks may vary. **Do not assume all components automatically emit the same metric names or spans.** Custom evaluation steps and business events typically require dedicated instrumentation.

A pipeline may look like:

```mermaid
flowchart LR
    U["User / API"] --> H["Spring controller"]
    H --> R["Retriever / VectorStore"]
    R --> P["Prompt assembly / advisors"]
    P --> C["ChatClient / ChatModel"]
    C --> T["Tool callbacks / backend"]
    T --> E["Answer / evaluator"]
    E --> O["Response"]
    H -. "observations" .-> X["Micrometer / OpenTelemetry"]
    R -. "latency + docs" .-> X
    C -. "latency + token usage" .-> X
    T -. "tool status" .-> X
    E -. "quality verdict" .-> X
```

### 9.1. What Should Logs Record at Each Stage?

| Stage | Useful logs | Avoid logging |
|---|---|---|
| API request | request ID, feature, standardized error code, general auth status. | Login tokens, private data. |
| Retrieval | query rewrite ID, top-k, chunk count, index version, empty-result reason. | Restricted raw documents or embedding vectors. |
| Prompt assembly | template version, actual chunks used, estimated tokens. | Full prompts containing PII by default. |
| Model | model/provider ID, token usage if reported, error type, retry. | API keys, verbatim sensitive user queries. |
| Tool | tool name, outcome, duration, operation ID in access-controlled logs. | Full payment numbers or sensitive arguments. |
| Evaluation | case ID, rubric version, verdict, failed claim type. | Raw corpus or gold answers in public logs. |

### 9.2. What Should Metrics Measure?

- **Request:** count, error rate, end-to-end p50/p95.
- **Retrieval:** duration, empty-result rate, chunk count before/after rerank, recall quality on datasets.
- **Model:** latency, input/output token usage as reported by the provider, timeouts, and rate limits.
- **Tool:** duration, failure/timeout/business rejection rate, retry count.
- **Evaluation:** pass rate by criterion such as relevance, groundedness, factual correctness, and tool consistency.
- **Cost:** estimated from token usage/model plus retrieval/reranker/tool/evaluation fees tracked by the project.

Specific metric names should be standardized within the system. Every metric must have a **unit, label set, measurement type, data source, and denominator rule**.

### 9.3. Where Should Trace Boundaries Be Placed?

Traces should help locate the **critical path** and time-consuming stages. Not every Java method needs a span. Useful spans typically include:

- API ingress and main orchestration.
- Vector search / retrieval / rerank.
- ChatModel invocation and retries.
- Tool invocation and backend requests.
- Custom validation and evaluation if their cost is significant.

When multiple tool calls run in parallel, the sum of span durations **can exceed end-to-end latency** because they overlap. Never sum the durations of all spans and conclude that is the user-facing response time.

## 10. Instrumentation Example with Micrometer

The following Java snippet illustrates combining **metrics, observations, and logs** for a custom processing step, such as answer quality evaluation. This class does not emit business events on its own; business events must be emitted by the component authorized to confirm the outcome.

Imports, configuration, and APIs must be adapted to the Spring Boot/Micrometer version used by the project.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.function.Supplier;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class AiEvaluationTelemetry {

    private static final Logger log =
        LoggerFactory.getLogger(AiEvaluationTelemetry.class);

    private final MeterRegistry meters;
    private final ObservationRegistry observations;

    public AiEvaluationTelemetry(
        MeterRegistry meters,
        ObservationRegistry observations
    ) {
        this.meters = meters;
        this.observations = observations;
    }

    public <T> T record(
        String criterion,
        String promptVersion,
        Supplier<T> evaluation
    ) {
        // Only use tags with a controlled value set.
        Observation observation = Observation
            .createNotStarted("app.ai.evaluation", observations)
            .lowCardinalityKeyValue("criterion", criterion)
            .lowCardinalityKeyValue("prompt.version", promptVersion)
            .start();

        Timer.Sample timer = Timer.start(meters);
        String outcome = "success";

        try (Observation.Scope ignored = observation.openScope()) {
            T result = evaluation.get();
            log.info("Evaluation finished: criterion={}, promptVersion={}",
                criterion, promptVersion);
            return result;
        }
        catch (RuntimeException ex) {
            outcome = "error";
            observation.error(ex);
            log.warn("Evaluation failed: criterion={}, errorType={}",
                criterion, ex.getClass().getSimpleName());
            throw ex;
        }
        finally {
            timer.stop(Timer.builder("app.ai.evaluation.duration")
                .tag("criterion", criterion)
                .tag("outcome", outcome)
                .register(meters));

            Counter.builder("app.ai.evaluation.executions")
                .tag("criterion", criterion)
                .tag("outcome", outcome)
                .register(meters)
                .increment();
            observation.stop();
        }
    }
}
```

**Code scope:** `Observation` represents an observed activity; whether it turns into a trace/span depends on configured observation handlers, tracers, and exporters. `Timer` measures the duration of the unit of work; `Counter` counts executions. This snippet does not automatically export traces to external systems or evaluate answer correctness.

In the code above, `outcome="success"` means **the evaluation step executed without throwing an exception**, not that **the answer was graded PASS**. For evaluation results, add an explicit verdict metric:

```text
evaluation_execution_outcome = success | error
evaluation_quality_verdict   = pass | fail | needs_review
```

If the application records `promptVersion` in a metric tag, cap and manage the number of active versions; do not put a per-request unique hash into tags. For `caseId` or `traceId`, use logs/traces instead of metric labels.

### 10.1. Connecting traceId to Logs

When the system has appropriate tracing and logging correlation configured, MDC/log encoders can be set up to include `traceId` and `spanId`. This **depends on configuration**: merely printing a string named `traceId` does not produce a distributed trace.

In asynchronous processing, context must be preserved appropriately across executors and messaging mechanisms; otherwise, callback logs can lose trace correlation even though the original request had a trace.

### 10.2. Separating Technical Metrics and Business Events

**Do not emit a business event inside a `finally` block just because a Java call finished.** Business events should be emitted at an authoritative transaction boundary:

```text
RefundService verifies permissions and policy.
RefundService writes completed status inside the transaction.
Outbox writes the corresponding RefundCompleted in the same transaction.
Publisher forwards committed events to the broker/consumer.

Observability:
  log: refund completed with permitted operation ID
  metric: increment completed transaction count
  trace: connect execution steps
  event: RefundCompleted published by the authoritative backend
```

In a real application, the implementation depends on the database, broker, and durability and consistency requirements. The key point is that **event semantics come from the business system**, not from the language model itself.

## 11. Connecting the Four Signals to AI Quality Evaluation

The SPRING_AI_EVALUATION_OBSERVABILITY module needs more than knowing the app is slow; it needs to know whether answers remain accurate and useful. To do so, evaluation results must be recorded in a **dedicated data layer**:

| Evaluation result | Aggregated metric | Log/trace for analysis | Authoritative evidence |
|---|---|---|---|
| Answer relevance | Pass/threshold rate or score by case group. | Case ID, prompt/model version, query, rubric error. | Dataset with intent and required facets. |
| Groundedness | Supported-claim rate, unsupported-claim count. | Used context IDs, failed claim, citation mapping. | Context actually passed into the model. |
| Factual correctness | Critical factual error count, pass rate. | Source version, conditions, comparison outcome. | Authoritative source of truth. |
| Tool-result consistency | False-success rate, mismatch count. | Tool span, operation ID, answer claim. | Verified backend state/business event. |
| Task success | Valid task completion rate. | Workflow trace and target IDs. | Final backend state/receipt. |
| Format/schema | Parse/schema pass rate. | Error type and violating field. | JSON Schema/contract validator. |

**Important:** LLM-based evaluators can time out or return unstable results. Record `evaluation_status=ERROR` separately from `verdict=FAIL`. Dropping all errored evaluator cases from reports without disclosure can bias quality metrics.

### 11.1. Example: Pinpointing Why RAG Quality Dropped

Run A uses prompt v1, Run B uses prompt v2 on the same corpus snapshot and question set:

| Signal | Run A | Run B | Needs investigation |
|---|---:|---:|---|
| p95 latency | 1.6 s | 2.5 s | Which stage slowed down? |
| Average input tokens | 2,200 | 5,900 | Did the context/prompt grow longer? |
| Groundedness pass rate | 94% | 86% | Is there source noise or extra claims? |
| Retrieval empty rate | 3% | 3% | Appears largely unchanged. |
| Estimated cost/request | 0.6 units | 1.1 units | Did model usage or call count increase? |

**Metrics** reveal the trend, but not the root cause. Open the failed **traces** from Run B: you may see ChatModel taking longer and input context growing. Read **structured logs** to see how many chunks were injected into the prompt; then inspect the **evaluation report** to identify which claims lacked source support.

Investigation conclusions must rest on cross-checked data, not just guessing "tokens increased so all errors are caused by tokens". The figures above are **hypothetical examples**, not Spring AI benchmark results.

### 11.2. Example: Business Outcome Mismatching the Answer

A trace shows `cancelBooking` was called and returned a valid HTTP response. Technical logs record `tool_call_completed`, yet the backend emitted `BookingCancellationRejected`. The assistant said "Booking cancelled":

```text
Technical trace status : OK
Business event         : BookingCancellationRejected
Assistant claim        : cancelled = true
Tool-result consistency: FAIL
Task success           : false
```

In this situation, optimizing the prompt/model is only part of the solution; an **authoritative outcome verification gate** is needed before emitting a confirmation message.

## 12. Signal Collection and Analysis Architecture

A viable observability architecture does not necessarily use a single platform:

```mermaid
flowchart TD
    APP["Spring AI / Spring Boot application"] --> OT["Micrometer observations / OpenTelemetry"]
    APP --> LOG["Structured logs"]
    APP --> DOMAIN["Business DB / outbox / event bus"]
    OT --> COL["Collector / exporter"]
    COL --> MET["Metrics backend"]
    COL --> TR["Tracing backend"]
    LOG --> LB["Log backend"]
    DOMAIN --> WH["Business warehouse / event consumers"]
    MET --> DASH["Dashboard / alerts"]
    TR --> DASH
    LB --> DASH
    WH --> ANALYTICS["Task success + business KPIs"]
    DASH -. "traceId / caseId" .-> ANALYTICS
```

### 12.1. Role of Each Component

- **Instrumentation:** code/libraries generating observations, timers, counters, and logs.
- **Collector/exporter:** collects, filters, transforms, and forwards signals to the appropriate backend.
- **Metrics backend:** stores time series and supports alerting and SLOs.
- **Tracing backend:** searches traces, analyzes spans, and inspects critical paths.
- **Log backend:** searches detailed records by timestamp and correlation IDs.
- **Event bus/warehouse:** stores, publishes, or analyzes business events per contract, supporting reconciliation and task success.
- **Evaluation store:** should store dataset version, verdict, rubric, model/prompt/pipeline version, and correlation IDs, even if a simplified diagram does not draw every store separately.

Do not assume an observability product replaces a transactional system or event store. Many platforms display logs, metrics, and traces on the same dashboard, yet **the semantics and reliability of the underlying source data still differ**.

### 12.2. Instrumentation Starts from Operational Questions

Before collecting everything, identify the questions you need answered:

1. **Has quality degraded?** Collect evaluation verdicts, case groups, and prompt/model/corpus versions.
2. **Where is the slow step?** Collect timers and spans for retrieval/model/tool/evaluator.
3. **Why did errors occur?** Collect logs classifying errors, sources, and relevant configuration.
4. **Did users achieve their goal?** Collect final state or authoritative business events.
5. **Where did cost change?** Collect token usage by model, retry counts, and tool/rerank/judge costs if applicable.

Each signal should only be collected at the **necessary level of detail**, with clear units, traceability, and retention policies.

## 13. Retention, Sampling, Cost, and Security

### 13.1. Sampling Must Not Corrupt the Source of Truth

Traces can use sampling to control storage volume. Logs can also be filtered by level or sampled. This makes sense for observability, however:

- A missing trace does not prove a request did not happen.
- A missing log does not prove a tool was not called.
- Critical business events **should not be randomly dropped like telemetry** if the system relies on them for transactions, audits, or reconciliation.
- If a metric is derived from sampled traces, you must know the sampling method before using it as an official rate.

For alert-driving rate metrics, it is usually best to instrument directly at the appropriate measurement point or use a sampling-adjusted calculation. Do not use the count of stored traces as the denominator for total traffic when sampling is active.

### 13.2. Choosing Retention by Value

| Signal type | Factors affecting retention |
|---|---|
| Log | Investigation needs, security, storage cost, legal/compliance. |
| Metric | SLOs, weekly/monthly trend comparisons, time-series cost. |
| Trace | Ability to open slow/failed cases, sampling, span storage cost. |
| Business event | Business obligations, reconciliation, replayability, and data retention regulations. |
| Evaluation dataset/report | Experiment reproducibility and version comparisons, authoritative ground truth. |

There is no single default retention number that fits every organization. Sensitive data should have appropriate deletion/redaction policies and clear access controls.

### 13.3. AI Data Carries Specific Risks

Prompts, retrieved context, tool arguments, model responses, and traces can contain:

- User data and private conversations.
- API keys or credentials accidentally included in prompts.
- Company documents, customer information, or access keys.
- Malicious instruction strings embedded inside retrieved documents.

By default, **disable or restrict logging raw prompts/completions**, enabling them only under controlled conditions for authorized environments and purposes. Do not put raw content into metric labels, especially high-cardinality values. For systems that require storage for evaluation, use redacted datasets and a separate access-controlled store.

## 14. Dashboards and Alerts for Spring AI Applications

A practical dashboard should be organized by objective:

| Dashboard group | Core metrics | Action on anomaly |
|---|---|---|
| **Reliability** | Request error rate, model timeout, tool timeout, retry rate. | Open error traces/logs and classify by provider, tool, network. |
| **Latency** | p50/p95 end-to-end and retrieval/model/tool/eval duration. | Locate the span or stage with increased duration. |
| **Quality** | Relevance pass, groundedness pass, critical fact errors. | Open evaluation cases, check corpus/prompt/model version. |
| **Tool correctness** | False success, pending/unknown, task success. | Reconcile verified business state and final answer. |
| **Cost** | Tokens, estimated cost/request, cost/resolved-case. | Check prompt length, retrieval top-k, judge, and retries. |
| **Business outcomes** | RefundCompleted, BookingCancelled, support resolution. | Reconcile event counts and business state from source systems. |

### 14.1. Alerts Must Have Follow-Up Actions

Examples:

- p95 latency exceeds SLO over a measurement window with sufficient samples → open slow traces by feature/pipeline version.
- Tool timeout rate spikes after deploy → filter by tool/provider and compare error logs.
- Critical factual error appears in the regression set → block the candidate and open cases with authoritative sources.
- Success confirmation mismatches business outcome → trigger incident response procedures, not just display numbers.

Avoid excessive alerts for metrics weakly tied to user impact. Alerts should have clear **thresholds, scope, evaluation window, severity, and owner**.

### 14.2. SLOs and Business KPIs Are Not the Same

An SLO such as "99% of requests respond within 3 seconds" is an operational target. A business KPI such as "support request resolution rate" reflects business outcomes. The two can move independently: a very fast chatbot can still make wrong decisions; a valid transaction may require asynchronous processing longer than chat response time.

Evaluating AI systems requires **technical SLOs**, **quality KPIs**, and **business outcomes**.

## 15. Comparing Prompt, Model, and Pipeline Versions

When deploying a new version, keep evaluation conditions sufficiently stable:

1. **Fixed dataset:** questions, gold facts, authoritative sources, and tool fixtures.
2. **Consistent rubric:** relevance, groundedness, factual correctness, task success, and rules for handling judge errors.
3. **Version metadata:** prompt, model, pipeline, corpus, evaluator, and tools.
4. **Metrics with identical units and denominators:** latency, cost, token usage, and errors calculated the same way.
5. **Linked traces/logs:** ability to inspect each degraded case.
6. **Business outcomes:** do not measure success purely by assistant phrasing; use verified state.

Example of two candidates:

| Metric (hypothetical) | Baseline A | Candidate B | Preliminary interpretation |
|---|---:|---:|---|
| Groundedness pass | 93% | 96% | B appears to use sources better. |
| p95 latency | 1.8 s | 2.6 s | B is slower; open traces. |
| Average input tokens | 2,000 | 3,900 | B uses a longer context. |
| Estimated cost/request | 0.7 units | 1.0 units | B is more expensive. |
| Tool-result mismatches | 0 | 2 | B has critical errors that must be investigated. |

Even though B improves groundedness, **two tool-result mismatch errors** may violate a mandatory quality gate. The version selection process must check hard constraints first before comparing relevance, latency, and cost. The figures above only illustrate the methodology.

### 15.1. From Metric to Trace, From Trace to Log and Event

An effective investigation sequence:

1. Dashboard alerts that p95 or quality score degraded.
2. Filter by feature, model/prompt/pipeline version, and case group.
3. Select a representative trace with high duration/error.
4. Locate the dominant span or tool branch with an abnormal result.
5. Look up related logs using trace/request ID to retrieve error codes and configuration details.
6. If a business action occurred, reconcile the operation ID with verified state/business events.
7. Open the evaluation record to identify which claim/criterion failed.
8. Propose a change, rerun on the same dataset, and verify no other regressions were introduced.

That is how you turn "the AI answers poorly" into a testable engineering hypothesis.

## 16. Common Misconceptions

1. **"If we already have logs, we don't need traces."** Logs record isolated details; traces connect steps and reveal the critical path.
2. **"A successful trace means the transaction succeeded."** A technical span does not replace a verified business outcome.
3. **"A high metric error rate immediately tells us the root cause."** It detects a trend; traces/logs are needed to find the root cause.
4. **"A business event is just a nicely named JSON log."** A business event has a contract, authoritative emitter, semantics, and potentially different durability requirements than logs.
5. **"A RefundCompleted log line means the event was durably published."** A log does not by itself prove a transaction/outbox/broker commit.
6. **"We can use traceId as a metric tag for traceability."** That is a very high-cardinality tag; use traces/logs instead.
7. **"No trace found means the request never existed."** Sampling, export failures, or broken context propagation can cause missing traces.
8. **"Total p95 = sum of each step's p95."** Stages can overlap and percentiles do not add linearly.
9. **"Collecting more observability data is always better."** It carries cost, cardinality, security risks, and latency impact.
10. **"Token metrics are enough to calculate every bill accurately."** Usage may be incomplete depending on the provider; pricing changes and non-token fees exist.
11. **"An LLM judge PASS means factual correctness is guaranteed."** You need gold references, calibrated rubrics, and separation of evaluation errors.
12. **"One dashboard showing all signals means every signal has equal reliability."** Semantics and sources of truth must still be assessed separately.

## 17. Practice Exercise

A Spring AI application uses RAG to look up policies, calls a booking cancellation tool, and runs quality evaluation. **Hypothetical** output:

```text
Request ID: req-100
Trace ID: trace-100
Prompt version: support-v4

Metrics:
  p95 end-to-end increased from 1.8s to 3.1s after deploy.
  tool timeout rate increased from 1% to 8%.
  groundedness pass rate dropped from 95% to 87%.

Trace (one slow request):
  retrieval: 230ms
  ChatModel: 900ms
  cancelBooking tool: timeout after 1700ms
  evaluator: 190ms

Log:
  WARN tool timeout; operationId=CXL-77
  INFO assistant answer generated

Backend:
  operationId=CXL-77
  verified status=UNKNOWN
  no BookingCancelled business event yet.

Assistant:
  "I have successfully cancelled booking BK-102."
```

### Questions

1. Classify which items are **logs**, **metrics**, **traces**, and **business outcome/events**.
2. Explain why the "assistant answer generated" span or `INFO` log does not prove the booking was cancelled.
3. Identify the most critical quality failure and the proper response.
4. List at least three correlation fields to record and the appropriate place to store each.
5. Propose two hypotheses to investigate p95 and groundedness after the deploy.
6. Design a metric to evaluate tool-result consistency and a simple dashboard.

### Suggested Answers

**Classification:**

- Metric: p95, tool timeout rate, groundedness pass rate.
- Trace: retrieval, ChatModel, tool, evaluator spans with their durations.
- Log: `WARN tool timeout` and `INFO assistant answer generated` lines.
- Business outcome: `verified status=UNKNOWN` from the backend; **no** completion business event yet. Not seeing an event in the pipeline also requires checking collection latency/reliability, so the authoritative backend state is the current basis.

**Critical failure:** the chatbot claimed successful cancellation when the tool timed out and the status is unknown. Proper response: "I have submitted the request, but I cannot yet verify whether booking BK-102 has been cancelled. Please check the status in the app or use the reference ID to verify." Only say "submitted the request" if the tool/backend actually confirmed request submission; if unsure, use "I have not been able to verify the cancellation result".

**Correlation:** `traceId` in logs/traces, `requestId` in logs/API, `operationId` in business/outbox records and access-controlled logs. Do not use per-transaction unique IDs as metric labels.

**Hypotheses:** increased tool timeouts lengthened end-to-end latency; prompt v4 or context assembly caused the model to generate unsupported claims. Cross-check traces, context IDs, input tokens, and evaluation cases across both versions to verify.

**Suggested metrics:** `tool_result_consistency_failures_total{tool="cancelBooking",type="false_success"}`, alongside `tool_calls_total{tool="cancelBooking",outcome="timeout"}` and p95 latency. Dashboard groups: *Latency*, *Tool health*, *Quality*, with links to traces, logs, and verified operation state. Metric names are illustrative team-designed examples.

## 18. Key Takeaways

**Logs** provide point-in-time detail; **metrics** track trends and drive alerts; **traces** follow stages of a single processing flow; **business events** record meaningful business facts from an authoritative source. When combining them in Spring AI, attach prompt/model/pipeline versions, correlation IDs, RAG sources, tool results, and evaluation verdicts to clearly see **performance, quality, and user outcomes**. Do not confuse technical status with transaction status; do not use one signal type to replace all others.

### References

- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observing ChatModel, AI components, and observability configuration.
- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): calling models and structuring responses.
- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool invocation flow and responses.
- [Micrometer Documentation](https://docs.micrometer.io/micrometer/reference/): metrics, observations, and tracing in the Java ecosystem.
- [OpenTelemetry Concepts](https://opentelemetry.io/docs/concepts/): traces, metrics, logs, context propagation, and sampling.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): format for propagating trace context across services.
