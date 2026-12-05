# Retaining Enough Investigative Evidence Without Repeating the Full Conversation

When a Spring AI application answers incorrectly, the root cause can lie in any of several stages: the prompt changed, the model returned a different output, the retriever picked the wrong documents, a tool failed, or input data no longer matched the previous run. If logs only record `Request failed`, there is practically nothing to investigate. If logs record the entire system prompt, user question, conversation history, RAG documents, and tool results at every stage, logs quickly bloat, duplicate data, and risk leaking sensitive information.

The goal of logging in AI applications is to retain **sufficient evidence to explain a single execution**: which run it was, which components it passed through, which configuration versions it used, what quantitative results it received, and where it failed. Conversation content should only be stored when there is a clear need, under a dedicated policy, and via a protected data store. Regular operational logs should contain metadata, references, and curated outcomes.

After this lesson, you will be able to:

- Design a shared evidence record across model, RAG, and tool steps.
- Link events using `request_id`, `trace_id`, and conversation references.
- Record prompt, model, index, and tool versions to compare across runs.
- Keep investigative information without copying prompts, questions, answers, or documents into every log.
- Separate diagnostic logs from storage for protected payloads and enforce access control.

## 1. Why Is Per-Run Evidence Necessary?

A low-quality answer is not necessarily the model's fault. For example, a user asks about a refund policy. The application retrieves three document snippets, calls the model, and replies that the customer is not eligible for a refund. Upon investigation, the team discovers the index had been updated, yet one service was still querying the older index version. With only the question and answer, the team struggles to tell whether the error came from retrieval or generation. If logs store document IDs, index version, similarity scores, prompt version, and model, the team can isolate the issue without logging the full text of documents.

An AI run typically follows these stages:

```mermaid
flowchart TD
    A[Receive request] --> B[Prepare prompt]
    B --> C[RAG retrieval]
    C --> D[Call model]
    D --> E{Tool call needed?}
    E -->|Yes| F[Execute tool]
    F --> D
    E -->|No| G[Validate and answer]
    G --> H[Record evaluation result]
```

Each stage should emit a concise event carrying the same run correlation ID. Grouping events by that ID allows operators to reconstruct the timeline and see which components participated. There is no need to put the entire conversation into every event.

Distinguish four types of data:

| Data Type | Role | Example |
|---|---|---|
| Event log | Indicates an event occurred and its outcome | `ai.retrieval.completed`, `ai.model.completed` |
| Trace/span | Shows order, parent-child relationships, and call timing | Retrieval span, model call span, tool call span |
| Metric | Shows overall trends across many requests | Error rate, p95 latency, average tokens |
| Evidence payload | Input/output content needed for review in select cases | Assembled prompt, selected chunks, model response |

Logs and traces help locate the exact run; metrics help spot trends; payloads allow exact reproduction yet require stricter control. Do not turn operational logs into copies of payloads.

## 2. Designing a Minimal Evidence Record

A useful record must answer five questions: **who or which flow ran, when it ran, which configuration it used, which components it passed through, and what the outcome was**. Establish a unified schema across services instead of letting each component invent field names.

### 2.1. Identification and Correlation Group

| Field | Meaning | Note |
|---|---|---|
| `event_id` | Unique event identifier | Generated fresh for each event |
| `event_name` | Standardized event name | E.g. `ai.model.completed` |
| `timestamp` | Time of occurrence | Use UTC and consistent formatting |
| `request_id` | Links a single business request | Kept constant across stages of the same request |
| `trace_id`, `span_id` | Links trace and observation span | Taken from tracing context if tracing is enabled |
| `conversation_ref` | Pseudonymized conversation reference | Do not log raw conversation ID if it can identify a user |
| `turn_index` | Position of current turn in conversation | Record only necessary sequence number |
| `service`, `environment` | Originating service and environment | Useful across multiple services or environments |

`request_id` and `trace_id` serve different purposes. A business request can create multiple spans; one system can also call another service within the same trace. Using both allows searching logs by request and following distributed execution paths.

If conversations must be linked across multiple requests, generate `conversation_ref` via HMAC with a separately managed secret key. Plain hashing is insufficient to protect IDs with small or guessable value spaces. Never use emails, phone numbers, or account IDs directly as correlation keys.

### 2.2. Configuration Version Group

Output quality can shift even when application source code has not changed. Therefore, every run should record versions that directly influence results:

- `prompt_id` and `prompt_version`: prompt identifier and deployed version.
- `provider`, `model`, `model_deployment`: actual provider, model, and deployment.
- `generation_config`: record only parameters meaningful for investigation such as temperature, token limit, or response format; never put prompt content in this field.
- `retriever`, `embedding_model`, `index_version`: retrieval configuration and vector store version.
- `tool_name`, `tool_version`: invoked tool and schema or implementation version.
- `application_version`: running application version.

Do not record an unversioned config string like `latest`. That value cannot tell you which configuration ran in the past. If a provider does not expose an immutable model version, record the model/deployment name requested by the application along with call timestamp and chosen settings.

### 2.3. Component Evidence Group

| Component | Should Record | Avoid Repeating |
|---|---|---|
| Prompt | `prompt_id`, `prompt_version`, template hash, or payload reference | Full system prompt and chat history |
| RAG | `index_version`, retriever, `top_k`, chunk/document ID, rank, score, result count | Full document text and full chunks in every log |
| Model | Model/deployment, token usage, finish reason, latency, retries | Repeating prompt and answer in start log, end log, and every span |
| Tool | Tool name, version, call ID, status, duration, error code | Full arguments and results containing sensitive data |
| Guardrail | Policy name, decision, reason code | Sensitive content that triggered the policy |
| Evaluation | Evaluator name, version, score, verdict | Full copies of input/output if evaluator only needs metadata |

For RAG, `document_id`, `chunk_id`, `rank`, `score`, and `index_version` are usually enough to answer “what did the retriever pick, and under which version?”. If chunk content needs reading, use an `evidence_ref` pointing to a store with proper access control.

For tools, record tool name and execution outcome. If you need to know whether arguments matched a previous run, you can store a fingerprint computed from normalized data with sensitive fields removed. Fingerprints only support comparison; they do not replace payloads required for reproduction.

### 2.4. Outcome Group

A completion event should include comparable measurements:

- `duration_ms` or separate latencies for retrieval, model, and tool.
- `prompt_tokens`, `completion_tokens`, `total_tokens` if the provider returns usage.
- `finish_reason`, `retry_count`, and `status`.
- `estimated_cost` alongside `pricing_version` if the system tracks cost.
- Standardized `error_code` and `error_type` on failure.
- `evaluation_score` and `evaluation_version` if evaluation runs inline.

Do not infer token usage from string length when the provider omits usage figures. When data is missing, record `null` or omit the field per schema; never log estimates as if they were actual measurements.

## 3. Using Short Events to Assemble a Timeline

Instead of one large log holding the entire conversation at every step, emit small events sharing the same `request_id` and trace context. For example:

```json
{
  "event_id": "evt-01J...",
  "event_name": "ai.retrieval.completed",
  "timestamp": "2026-11-27T12:30:15.241Z",
  "request_id": "req-7f2...",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "conversation_ref": "hmac:v3:8d91...",
  "component": "knowledge-retriever",
  "retriever": "support-policy-search",
  "index_version": "support-policy-2026-11-20",
  "top_k": 4,
  "result_count": 3,
  "selected_chunks": [
    {"chunk_id": "refund-12-03", "rank": 1, "score": 0.91},
    {"chunk_id": "refund-08-01", "rank": 2, "score": 0.84},
    {"chunk_id": "refund-09-02", "rank": 3, "score": 0.79}
  ],
  "duration_ms": 38
}
```

This event tells you which three chunks the retriever picked, in what order, and at what scores. It contains neither the question nor chunk text. Authorized personnel can use `chunk_id` and `index_version` to look up the corresponding document version.

A complete request can emit events in sequence:

| Event | Key Information |
|---|---|
| `ai.request.started` | request/trace ID, service, environment |
| `ai.prompt.prepared` | prompt ID/version, message count, payload reference if any |
| `ai.retrieval.completed` | index version, chunk IDs, scores, duration |
| `ai.tool.completed` | tool, call ID, status, duration, error code |
| `ai.model.completed` | model, token usage, finish reason, duration |
| `ai.evaluation.completed` | evaluator/version, score, verdict |
| `ai.request.completed` | total duration, status, and summary result |
| `ai.request.failed` | failing stage, error code, retry count |

Not every request involves RAG, tools, or evaluation. Emit events only for stages that actually run. Completion events should be written on both success and failure so the system can compute error rates and completion times.

## 4. Structured Logging in Spring Boot and Spring AI

Structured logs allow log systems to search by field instead of parsing free-form sentences. With SLF4J 2.x, you can use the fluent logging API to attach key-value pairs. The example below logs only curated metadata:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public class AiEvidenceLogger {

    private static final Logger log =
            LoggerFactory.getLogger(AiEvidenceLogger.class);

    public void retrievalCompleted(
            String requestId,
            String indexVersion,
            int topK,
            int resultCount,
            long durationMs) {

        log.atInfo()
                .addKeyValue("event_name", "ai.retrieval.completed")
                .addKeyValue("request_id", requestId)
                .addKeyValue("index_version", indexVersion)
                .addKeyValue("top_k", topK)
                .addKeyValue("result_count", resultCount)
                .addKeyValue("duration_ms", durationMs)
                .log("AI retrieval completed");
    }

    public void modelCompleted(
            String requestId,
            String model,
            Number promptTokens,
            Number completionTokens,
            String finishReason,
            long durationMs) {

        log.atInfo()
                .addKeyValue("event_name", "ai.model.completed")
                .addKeyValue("request_id", requestId)
                .addKeyValue("model", model)
                .addKeyValue("prompt_tokens", promptTokens)
                .addKeyValue("completion_tokens", completionTokens)
                .addKeyValue("finish_reason", finishReason)
                .addKeyValue("duration_ms", durationMs)
                .log("AI model call completed");
    }

    public void modelFailed(
            String requestId,
            String errorCode,
            long durationMs) {

        log.atError()
                .addKeyValue("event_name", "ai.model.failed")
                .addKeyValue("request_id", requestId)
                .addKeyValue("error_code", errorCode)
                .addKeyValue("duration_ms", durationMs)
                .log("AI model call failed");
    }
}
```

This is an event-logging class; `requestId`, `indexVersion`, and metrics must come from the actual execution context and results. Generate `requestId` at the request intake boundary and propagate it across related services. Do not generate a new ID in each layer, otherwise events cannot be joined.

### 4.1. Retaining Metadata from `ChatResponse`

Calling only `.content()` conveniently returns the answer text, yet discards `ChatResponse` needed to read call metadata. When token usage or finish reason is required, retrieve `ChatResponse`:

```java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class AnswerService {

    private final ChatClient chatClient;
    private final AiEvidenceLogger evidenceLogger;

    public AnswerService(
            ChatClient.Builder chatClientBuilder,
            AiEvidenceLogger evidenceLogger) {
        this.chatClient = chatClientBuilder.build();
        this.evidenceLogger = evidenceLogger;
    }

    public String answer(String requestId, String question) {
        long startedAt = System.nanoTime();
        try {
            ChatResponse response = chatClient.prompt()
                    .user(question)
                    .call()
                    .chatResponse();

            long durationMs =
                    (System.nanoTime() - startedAt) / 1_000_000;
            Usage usage = response.getMetadata().getUsage();
            Number promptTokens =
                    usage == null ? null : usage.getPromptTokens();
            Number completionTokens =
                    usage == null ? null : usage.getCompletionTokens();

            evidenceLogger.modelCompleted(
                    requestId,
                    "configured-model-name",
                    promptTokens,
                    completionTokens,
                    response.getResult().getMetadata().getFinishReason(),
                    durationMs);

            return response.getResult().getOutput().getText();
        } catch (RuntimeException exception) {
            long durationMs =
                    (System.nanoTime() - startedAt) / 1_000_000;
            evidenceLogger.modelFailed(
                    requestId,
                    "MODEL_CALL_FAILED",
                    durationMs);
            throw exception;
        }
    }
}
```

This example focuses on keeping `ChatResponse` to read usage. The model name should come from the application's actual model/deployment configuration or provider-returned metadata; replace `configured-model-name` with that value. Providers may omit usage or finish reason in some cases, so production code must allow these fields to be absent. When a model call throws an exception, the example logs a failure event with a standardized error code and elapsed duration, then preserves the application's exception handling. A real error classifier should map exceptions onto a finite code set rather than putting raw exception messages into logs.

Metadata APIs may vary slightly across Spring AI versions and providers. Verify `ChatResponse`, `Usage`, and metadata types for the provider used in your project before applying this pattern. Never fabricate token counts or finish reasons when the response does not supply them.

### 4.2. Linking Logs with Traces

If the application already uses Micrometer Tracing or OpenTelemetry, let the tracing context manage `trace_id` and `span_id`. Logs produced inside that context should carry corresponding correlation fields per Spring Boot's logging configuration. When calling other services, propagate trace context via the configured propagation mechanism.

`request_id` remains useful at the business layer because it can be returned in response headers or used to look up support tickets. `trace_id` is useful for following distributed calls. Do not use these IDs as metric labels due to their very high cardinality.

## 5. Storing Payloads Separately When Reproduction Is Truly Needed

Metadata and fingerprints help diagnose many issues, yet cannot exactly reproduce a run if prompt content, documents, or responses have changed. There are cases where payloads must be retained, such as investigating severe incidents, verifying an evaluation outcome, or comparing model behavior before and after an upgrade.

In such cases, use a two-tier model:

1. **Operational logs:** record metadata, versions, document IDs, measurements, and a random `evidence_ref`.
2. **Controlled payload store:** store filtered, encrypted payloads with separate access permissions, retention periods, and access auditing.

Example log holding only a reference:

```json
{
  "event_name": "ai.request.completed",
  "request_id": "req-7f2...",
  "prompt_id": "support-answer",
  "prompt_version": "18",
  "model": "configured-model-name",
  "evidence_ref": "evd-01J...",
  "duration_ms": 842,
  "total_tokens": 1260,
  "status": "success"
}
```

`evidence_ref` should not be a public URL or a guessable path. The lookup service must authenticate users, verify tenant and access-purpose permissions, and write audit logs. Payloads must be encrypted at rest and in transit, have automatic expiry, support deletion requests, and contain only permitted fields.

Do not enable payload capture for all requests just “in case.” You can apply controlled sampling for successful requests, always keep metadata for failed requests, and enable time-bounded capture during incidents or approved investigations. Sampling must not drop events needed to calculate error rates or safety checks.

## 6. Protecting Data Immediately Before Logging

Once data enters centralized logs, many systems and teams can access it. Therefore, data filtering must occur before calling the logger. Never rely on masking data in dashboards or after logs have been shipped.

Apply these principles:

- **Allowlist fields:** log only fields defined in the schema. Never serialize full requests, responses, framework objects, or exception contexts.
- **Redact by data type:** remove API keys, authorization headers, cookies, passwords, access tokens, personally identifiable information, and sensitive business data.
- **Pseudonymize IDs:** use reference IDs or HMAC with versioned keys; restrict key access and maintain a rotation plan.
- **Prevent log injection:** use a structured logger, never concatenate arbitrary inputs into log strings; bound length and strip control characters when needed.
- **Limit permissions and retention:** enforce role-based access control, encrypt logs, set appropriate retention, and audit payload access.
- **Do not enable broad DEBUG in production:** debug logging may expose requests/responses emitted automatically by libraries. Inspect logger settings of clients and middleware.

Specifically, never log full `ChatRequest`, `ChatResponse`, `Prompt`, `Message`, tool arguments, or retrieval results simply because those objects are handy. They can contain user content, internal system data, or secrets. Convert them into an evidence DTO containing only approved fields.

## 7. Choosing Appropriate Log Levels and Frequencies

| Log Level | When to Use | Example |
|---|---|---|
| `ERROR` | Request failed or system cannot continue | Provider timeout, unrecoverable tool error |
| `WARN` | Unusual outcome yet flow continues | Retry, fallback model, retrieval returned empty |
| `INFO` | Key business milestones and summary outcomes | Request completed, model call completed |
| `DEBUG` | Details for development or time-bounded investigation | Filtered diagnostic info in appropriate environment |

Do not emit an `INFO` line for every token or streaming chunk if the system only needs total duration and status. For streaming, record start time, time to first token (`time_to_first_token`), completion time, total tokens, and terminal status. Emit per-chunk events only for specific investigative needs.

Keep high-cardinality event logs in logging/tracing systems, while using low-cardinality metric labels. For instance, `request_id`, `conversation_ref`, `document_id`, and `trace_id` are suited for searching logs; they are unsuitable as Prometheus labels. Metrics should group by service, model, operation, status, or finite error groups.

## 8. Workflow for Investigating a Low-Quality Answer

When receiving a report of a wrong answer, investigate in sequence:

1. Find `request_id` or `trace_id` from logs, response headers, or support tickets.
2. Join events by ID and reconstruct the timeline: request, retrieval, model, tool, evaluation.
3. Check `application_version`, `prompt_version`, model/deployment, `index_version`, and tool version.
4. Check retrieval evidence: result count, chunk IDs, ranks, and scores. Determine whether failure occurred before or after retrieval.
5. Check token usage, finish reason, latency, retries, and provider errors to spot limits or timeouts.
6. Compare evaluator score and verdict against evaluator version. Low scores may stem from the model, data, prompt, or the evaluation criteria itself.
7. Open `evidence_ref` only if metadata is insufficient and the investigator has payload access permissions.
8. Record investigation findings in terms of root cause, evidence, involved versions, and corrective actions; avoid copying sensitive payloads into tickets.

For instance, if many requests begin answering poorly after a release, group by `prompt_version`, `model`, and `index_version`. If relevance scores drop while model and prompt are unchanged, inspect the index or retriever first. If retrieval holds steady yet token usage, finish reason, or evaluator score shifts by model deployment, focus on the model and generation settings. Versioned evidence enables evidence-based comparisons instead of guesswork.

## 9. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Logging the full conversation at every stage | Huge logs, duplicate data, heightened leak risk | Log event metadata; use a separate payload store when needed |
| Each service creating its own correlation ID | Events cannot be joined | Create IDs at the request boundary and propagate throughout |
| Logging model name only as `latest` | Cannot identify historical configuration | Log provider, deployment, and actual configuration/version |
| Logging only the final answer | Unknown whether error arose in retrieval, tool, or model | Emit events per stage |
| Logging verbatim exception messages | May expose URLs, queries, or sensitive data | Standardize `error_code`, `error_type`; retain stack traces per policy |
| Using request ID as a metric label | Creates extreme cardinality, overloading metrics systems | Keep IDs in logs/traces; metrics use finite labels |
| Storing a fingerprint and treating it as reproduction | Cannot reconstruct content from a fingerprint alone | Use fingerprints for comparison; payload references for controlled lookup |
| Enabling debug logging across all libraries in production | Can unintentionally broadcast payloads | Check per-package loggers and set the minimum required log level |

## 10. Hands-On Exercise

An internal Q&A pipeline uses Spring AI, RAG, and the `orderLookup` tool. A user reports that an order status answer is inaccurate. Currently, logs contain only the question, final answer, and the line `Chat call completed`.

Design the evidence set for this request:

1. Select identification and correlation fields needed to locate the entire run.
2. Specify metadata to log for the retriever: index version, chunk IDs, ranks, scores, and duration.
3. Specify metadata for `orderLookup`: tool version, call ID, status, duration, and error code; indicate which argument fields must be dropped or pseudonymized.
4. Specify metadata for the model: provider, model/deployment, prompt version, token usage, finish reason, and latency.
5. Decide when payloads need storing and how to issue `evidence_ref`.
6. Write a JSON `ai.request.completed` event containing no question, answer, or order data.

**Self-check criteria:** someone else can find the exact request, see which prompt/model/index/tool versions ran, see which chunks retrieval selected, tell whether the tool succeeded or failed, and measure latency/token usage. That person does not need permission to read conversation content to perform the first step of investigation.

## 11. Pre-Production Logging Checklist

- [ ] Every key event uses a unified schema and event naming convention.
- [ ] `request_id` is generated once and propagated across stages; trace context is propagated.
- [ ] Logs record prompt, model/deployment, index, tool, and application versions.
- [ ] Retrieval logs contain IDs, ranks, scores, and version; no full chunk text.
- [ ] Tool logs contain name, status, duration, and error code; arguments are filtered.
- [ ] Model logs contain usage and finish reason when provided by the provider; missing numbers are never fabricated.
- [ ] Sensitive data is filtered before writing logs.
- [ ] Payloads needed for reproduction are stored separately, encrypted, access-controlled, audited, and governed by retention.
- [ ] Error logs remain sufficient for investigation; sampling does not drop critical events.
- [ ] Metrics never use high-cardinality IDs as labels.

A strong logging system preserves the connections across requests, traces, configuration versions, retrieval, tools, models, and evaluation outcomes. When original content must be viewed, operators go through a controlled reference. This structure enables evidence-backed investigations, cross-version quality comparisons, and limits duplication of conversation data across the logging system.
