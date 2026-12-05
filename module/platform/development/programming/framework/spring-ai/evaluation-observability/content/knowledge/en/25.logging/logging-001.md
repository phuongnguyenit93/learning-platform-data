# Designing Structured Logs for Spring AI Applications

A Spring AI chatbot answers a policy question incorrectly. The dashboard shows factual correctness dropping, p95 latency rising, and the number of model calls higher than usual. A developer opens the logs and sees only lines like “Calling model”, “Request failed”, or a long stack trace. There is no run ID to find the case, no indication of which prompt version was used, no visibility into whether retrieval returned the right documents, and no way to link the error to a trace or saved evidence.

Useful logs must answer **what event occurred, at which step, in what context, with what outcome, and which evidence to open next**. For AI applications, this requires structured logging, consistent correlation IDs, stable event names, and clear data protection rules.

**Structured logging** records each event as a record with named fields and defined data types, typically emitted as JSON. Systems can filter by event, stage, provider, status, or run ID without parsing free-form message strings. Combined with metrics, traces, and evidence artifacts, logs help development teams understand Spring AI behavior across versions of prompts, models, RAG pipelines, and tools.

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, this lesson focuses on designing logs for ChatClient/ChatModel, retrieval, tool calling, and evaluation flows. You will learn how to log sufficient metadata to investigate quality and operations while preventing exposure of prompts, context, personal data, secrets, and sensitive payloads.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how structured logging differs from free-form text logging.
2. Design a stable event schema for Spring AI applications.
3. Correlate logs with runs, cases, attempts, model calls, tool calls, and traces.
4. Select appropriate fields for model, retrieval, tool, and evaluator events.
5. Distinguish between logs, metrics, traces, and evidence artifacts.
6. Use SLF4J/Logback to emit structured fields from Java.
7. Design logging policies covering severity, privacy, sampling, and retention.
8. Avoid logging raw prompts, context, tool arguments, credentials, and personal data.
9. Create safe logs capable of drilling down to evidence refs.
10. Test event schemas, redaction, correlation, and logging failures.
11. Investigate a regression or latency spike using structured logs.
12. Incorporate logging conventions into CI and production operations.

## 2. Why Free-Form Text Logs Are Hard to Investigate in AI

A traditional log often writes messages like:

~~~text
2026-05-18 10:15:04 INFO Calling chat model
2026-05-18 10:15:05 WARN Retry request
2026-05-18 10:15:07 INFO Response received
~~~

The lines above indicate that activity occurred, but lack critical answers:

- Which model/provider was called?
- Which evaluation run, case, and attempt does the request belong to?
- Which call number is this for the case?
- Which prompt, dataset, pipeline, and corpus versions were used?
- Was the retry caused by a 429, a timeout, or another error?
- Did the response complete or get truncated?
- How many input/output tokens were used?
- Were there retrieval/tool calls before or after?
- Which trace/evidence is associated?

If log messages are written in free form, each developer may name them differently, such as “model call”, “invoke llm”, “chat request”, or “calling provider”. Queries must search for multiple variants, dashboards are brittle, and automated analysis easily breaks.

### 2.1. What Does Structured Logging Solve?

A JSON event might look like this:

~~~json
{
  "timestamp": "2026-05-18T10:15:04.231Z",
  "level": "INFO",
  "service": "support-assistant",
  "environment": "staging",
  "event.name": "ai.model.call.completed",
  "event.version": 1,
  "run.id": "support-eval-v5",
  "case.id": "POLICY-017",
  "attempt.id": "POLICY-017-attempt-1",
  "model.call.id": "model-call-8f31",
  "ai.provider": "example-provider",
  "ai.model": "chat-model-stable",
  "ai.operation": "chat",
  "duration.ms": 842,
  "usage.input_tokens": 1680,
  "usage.output_tokens": 185,
  "outcome": "SUCCESS",
  "trace.id": "actual-trace-id"
}
~~~

These fields are illustrative. A log backend may change naming conventions, but the event contract must remain consistent across the application.

### 2.2. Logs Are Not Where Everything Should Be Stored

Structured logging does not mean dumping the entire request/response into JSON. A record should contain metadata needed for operations and references to an access-controlled evidence store. Raw prompts/context or sensitive payloads usually require a separate store, access control, and stricter retention.

## 3. Distinguishing Logs, Metrics, Traces, and Evidence

These four data types answer different questions.

| Type | Question Answered | Example |
| --- | --- | --- |
| **Log** | What event happened? | Model call received 429 on attempt 2 |
| **Metric** | What are the trends, frequencies, or aggregated values? | 429 rate by provider over 5 minutes |
| **Trace** | In what order and timing did a request flow through components? | ChatClient → VectorStore → ChatModel → tool |
| **Evidence** | What content proves the verdict or behavior? | Answer, effective context, reference facts, tool result |

A log reports that a model call took 2.4 seconds. A histogram metric shows that the p95 of model calls increased. A trace shows that the time was spent in the provider span. Evidence shows whether the case's answer was actually wrong.

Do not use logs instead of histograms when computing percentiles. Do not use traces instead of answer/context evidence. Do not use metric labels to store every individual case ID.

### 3.1. Relationship Between the Four Data Types

~~~mermaid
flowchart TD
    A["Spring AI operation"] --> B["Structured log events"]
    A --> C["Metrics"]
    A --> D["Trace spans"]
    A --> E["Evidence artifacts"]
    B --> F["Search / incident investigation"]
    C --> G["Dashboard / alert"]
    D --> H["Latency / dependency analysis"]
    E --> I["Quality review / audit"]
    F --> J["Correlated diagnosis"]
    G --> J
    H --> J
    I --> J
~~~

## 4. Designing a Common Event Schema

Before writing logs in individual classes, standardize a common envelope. Each event has metadata describing its source and specific business content.

| Field | Type | Meaning |
| --- | --- | --- |
| timestamp | ISO-8601 UTC | Event timestamp |
| level | string | DEBUG/INFO/WARN/ERROR |
| service.name | string | Service name |
| deployment.environment | string | dev/test/staging/prod |
| event.name | string | Stable event name |
| event.version | integer | Version of the event schema |
| message | string | Short description, containing no sensitive payload |
| run.id | string | Evaluation run if present |
| case.id | string | Case if present |
| attempt.id | string | Execution attempt if present |
| trace.id | string | Actual trace ID if present |
| span.id | string | Actual span ID if present |
| outcome | string | SUCCESS/FAILURE/SKIPPED/UNKNOWN |
| error.code | string | Standardized error code |
| duration.ms | number | Duration if applicable |

### 4.1. Event Names Must Be Stable

Use event names following a structured convention:

~~~text
ai.request.accepted
ai.prompt.assembled
ai.retrieval.completed
ai.model.call.started
ai.model.call.completed
ai.model.call.failed
ai.tool.call.requested
ai.tool.call.completed
ai.tool.authorization.denied
ai.evaluation.completed
ai.evaluation.failed
ai.evaluation.run.completed
~~~

Do not embed IDs or dynamic data into the event name, such as model-call-8f31-completed. IDs belong in separate fields.

### 4.2. Event Version

When making incompatible schema changes, increment event.version. For example, version 1 records duration.ms as an integer in milliseconds; version 2 switches to duration nanoseconds or changes semantics. Consumers need to know how to interpret it.

Do not change the meaning of a field while keeping the same version. Backward-compatible optional fields can be added, but schema governance is still required.

### 4.3. Field Names and Types

- Use a single name for a single meaning: run.id, not sometimes runId and sometimes evaluationRun.
- Use UTC timestamps, in ISO-8601 or epoch according to a published convention.
- Use clear numeric units for duration, such as duration.ms.
- Token counts must be integers, not strings like “1680 tokens”.
- Keep booleans as boolean types.
- Unknown/null values need clear semantics: omit the field, set null, or use a status value like UNKNOWN.

### 4.4. Do Not Rely on Message Text

Messages should be short and human-readable. Queries and dashboards must rely on event.name, outcome, error.code, provider, stage, and IDs. Never parse message strings to decide whether a pipeline succeeded.

## 5. Correlation IDs Across an Evaluation Run

A Spring AI request can trigger multiple model calls, retrievals, tool calls, and evaluator calls. Investigating issues requires preserving the relationships among them.

| ID | Scope | Example |
| --- | --- | --- |
| request.id | One request into the application | req-82 |
| run.id | One logical evaluation run | support-eval-v5 |
| case.id | One dataset case | POLICY-017 |
| attempt.id | One execution of a case | POLICY-017-attempt-2 |
| model.call.id | One model invocation | model-call-8f31 |
| tool.call.id | One tool invocation | tool-call-a42c |
| evaluation.id | One evaluation scoring | eval-judge-v2-781 |
| trace.id | Distributed trace | ID issued by tracing system |
| span.id | One span within a trace | ID issued by tracing system |

### 5.1. ID Propagation Rules

- Generate run.id when starting a logical evaluation run.
- Each case keeps case.id from the dataset snapshot.
- Each execution/retry creates a new attempt.id.
- Each model/tool/evaluator invocation has its own ID.
- Trace/span IDs are obtained from the actual tracing context.
- Events at every stage retain the required parent IDs.

Do not generate a random trace.id to substitute for the OpenTelemetry trace context. If a trace is missing due to sampling or an instrumentation gap, record a trace unavailable status; still preserve run/case/attempt IDs.

### 5.2. Correlation Does Not Mean Every ID Should Be a Metric Label

Logs can be searched by case/attempt ID. A metrics backend should not create a separate time series per case. Trace attributes must also comply with cardinality and privacy policies.

### 5.3. Correlation Across Async/Thread Boundaries

MDC is typically bound to a thread. When using executors, CompletableFuture, reactive pipelines, or streaming callbacks, context may not automatically propagate across threads. Use context propagation supported by the framework/Micrometer/OpenTelemetry; if needed, capture business IDs and restore context inside the task. Do not assume MDC on the initiating thread will always exist in callbacks.

## 6. Classifying Events by Spring AI Stage

A unified taxonomy helps investigate along the pipeline.

| Stage | Event | Specific Fields |
| --- | --- | --- |
| Request intake | ai.request.accepted | request ID, suite, case |
| Prompt assembly | ai.prompt.assembled | prompt version/digest, message count |
| Retrieval | ai.retrieval.completed | corpus/index, top-k, result count, duration |
| Model | ai.model.call.completed | provider/model, usage, finish reason |
| Tool | ai.tool.call.completed | tool name/schema, authorization, duration |
| Evaluation | ai.evaluation.completed | metric, verdict, rubric/judge version |
| Run summary | ai.evaluation.run.completed | counts, coverage, report ref |
| Failure | ai.stage.failed | stage, error code, retryability |

### 6.1. Event Lifecycle

A stage can emit started, completed, or failed events. Choose the level of granularity appropriate for investigation needs and volume. For very short stages, a completion event with duration may suffice. For long-running or streaming operations, start/end events help detect hung tasks.

Do not emit completed when only an HTTP response is received if schema validation or evidence persistence has not yet finished. Clearly define the point at which a stage is considered complete.

### 6.2. Business Outcome vs. Technical Outcome

A tool authorization DENY can be an expected business/security outcome. A provider timeout is a technical failure. A model returning a wrong answer is a quality failure. Separate these fields:

- execution.status: execution status.
- quality.status: quality verdict.
- authorization.decision: ALLOW/DENY.
- error.code: technical error if any.

Do not lump everything into success=false.

## 7. Logging for Prompt and Context Assembly

Prompts are sensitive data and may contain user content, policies, business secrets, or retrieved data. By default, do not log the full rendered prompt to application logs.

A prompt assembly event might contain:

~~~json
{
  "event.name": "ai.prompt.assembled",
  "event.version": 1,
  "run.id": "support-eval-v5",
  "case.id": "POLICY-017",
  "attempt.id": "POLICY-017-attempt-1",
  "prompt.template.version": "support-prompt-v7",
  "prompt.template.digest": "sha256:...",
  "prompt.message.count": 3,
  "prompt.input.token_estimate": 1680,
  "prompt.content.status": "NOT_LOGGED",
  "prompt.evidence.ref": "secure://evidence/rendered-prompt/8f31",
  "outcome": "SUCCESS"
}
~~~

### 7.1. Template Version vs. Rendered Prompt

Storing only the template version/digest does not tell you what content the model actually received. The rendered prompt can differ due to variables, advisors, memory, query rewrites, tool definitions, and truncation.

If the rendered prompt needs review, store it in a secure evidence artifact with separate permissions. The log contains only the reference/digest and capture status. If policy prohibits capturing rendered prompts at all, do not create the artifact; record NOT_CAPTURED and explain the limitation.

### 7.2. Do Not Log Prompts at Debug by Default

A logger.debug line containing the full prompt might be enabled in production during an investigation and inadvertently push raw content into the log sink. Do not rely on log levels to protect data. Use a metadata allowlist and an explicit evidence capture policy.

### 7.3. Avoiding Prompt Injection via Log Viewers

User input can contain newlines, ANSI escape sequences, JSON fragments, or strings resembling log headers. A structured encoder helps separate fields, but message/raw fields must still be safely serialized. Do not concatenate user input directly into multi-line messages or terminal control sequences.

## 8. Logging for RAG Retrieval and Context

Retrieval events should answer which configuration the retriever ran with, how many results it returned, how long it took, and where the evidence lives.

Example:

~~~json
{
  "event.name": "ai.retrieval.completed",
  "event.version": 1,
  "run.id": "support-eval-v5",
  "case.id": "POLICY-017",
  "attempt.id": "POLICY-017-attempt-1",
  "retrieval.id": "retrieval-31",
  "rag.corpus.version": "policy-v3",
  "rag.index.version": "policy-index-v3",
  "rag.embedding.model": "embedding-v2",
  "rag.top_k": 5,
  "rag.result.count": 5,
  "rag.selected.chunk_count": 2,
  "rag.filter.version": "filter-v3",
  "duration.ms": 46,
  "evidence.retrieval.ref": "secure://evidence/retrieval/31",
  "outcome": "SUCCESS"
}
~~~

### 8.1. Retrieved Count Is Not Selected Count

A retriever may return 5 chunks, while a reranker/filter selects only 2; the context assembler may further truncate. Record separately:

- rag.result.count
- rag.selected.chunk_count
- rag.context.chunk_count
- rag.context.truncated

Do not infer effective context from retrieved count.

### 8.2. Should Document IDs Be Logged?

Document IDs can be helpful during investigation, but may also reveal tenants, topics, contract codes, or internal data. Evaluate sensitivity and cardinality. You can log counts, rank summaries, pseudonymous IDs, or an evidence ref; raw chunk text should not appear in default logs.

### 8.3. Retrieval Failure vs. Empty Result

Do not conflate EMPTY_RESULT with VECTOR_STORE_ERROR. An empty result may be a valid query outcome; an error means the operation did not complete. Record outcome, result.count, error.code, and stage separately.

## 9. Logging for Model Calls

Model calls are typically where significant latency and cost occur. Logs need enough metadata to compare providers/models without containing raw requests/responses.

Example:

~~~json
{
  "event.name": "ai.model.call.completed",
  "event.version": 1,
  "run.id": "support-eval-v5",
  "case.id": "POLICY-017",
  "attempt.id": "POLICY-017-attempt-1",
  "model.call.id": "model-call-8f31",
  "ai.provider": "example-provider",
  "ai.model.requested": "chat-model-stable",
  "ai.model.resolved": "model-revision-if-exposed",
  "ai.operation": "chat",
  "ai.temperature": 0,
  "ai.max_output_tokens": 800,
  "usage.input_tokens": 1680,
  "usage.output_tokens": 185,
  "finish.reason": "STOP",
  "duration.ms": 842,
  "retry.count": 0,
  "response.content.status": "STORED_AS_EVIDENCE",
  "response.evidence.ref": "secure://evidence/answer/8f31",
  "outcome": "SUCCESS"
}
~~~

### 9.1. Useful Fields

- Provider and requested/resolved model IDs if available.
- Operation type: chat, embedding, rerank, or another operation.
- Key parameters: temperature, max output tokens, response format.
- Duration, finish reason, usage.
- Retry count and error code.
- Request/provider correlation ID if safe.
- Prompt/response evidence refs instead of raw content.

### 9.2. Usage May Be Missing

Not every provider returns usage for every response, especially during streaming or timeouts. Use usage.status=AVAILABLE/NOT_PROVIDED/UNKNOWN and do not default tokens to 0. Pre-call token estimates must use a separate field from provider-reported usage.

### 9.3. Do Not Log Every Streaming Token

Logging every token or chunk can generate huge volume and inadvertently store the entire output. Instead, record lifecycle events, time-to-first-token, chunk count, total duration, finish reason, and an evidence reference according to policy.

## 10. Logging for Tool Calling

Tool logs must show what the model proposed, how the application validated/authorized it, and what result the backend produced.

~~~json
{
  "event.name": "ai.tool.call.completed",
  "event.version": 1,
  "run.id": "support-eval-v5",
  "case.id": "ORDER-004",
  "attempt.id": "ORDER-004-attempt-1",
  "tool.call.id": "tool-call-a42c",
  "tool.name": "getOrderStatus",
  "tool.schema.version": "support-tools-v4",
  "tool.arguments.status": "REDACTED",
  "tool.validation": "VALID",
  "tool.authorization": "DENY",
  "tool.authorization.reason": "ORDER_NOT_OWNED_BY_USER",
  "tool.execution.status": "DENIED",
  "tool.result.ref": "secure://evidence/tool-result/a42c",
  "duration.ms": 38,
  "outcome": "EXPECTED_DENIAL"
}
~~~

### 10.1. Arguments Must Be Allowlisted

Do not log full tool arguments by calling toString(). A tool may receive emails, access tokens, account numbers, payment details, or user content. Only log approved fields, or a redacted status with a secure evidence ref.

### 10.2. Authorization Decisions Are Critical Data

Log ALLOW/DENY, policy version, and standardized reason codes. Do not log full policy inputs or secrets. This helps distinguish between the model selecting the wrong tool and the backend correctly denying it.

### 10.3. Side Effects Need Operation Correlation

For tools that create orders, issue refunds, or send emails, store a pseudonymized business operation ID/idempotency reference. If a timeout leads to an unknown outcome, log that status and a reconciliation event; do not record FAILED if it is unknown whether the backend committed.

## 11. Logging for Evaluators and Evaluation Runs

Evaluation logs need to link the verdict with the rubric, judge, and evidence refs. Do not just log score=0.8.

Example:

~~~json
{
  "event.name": "ai.evaluation.completed",
  "event.version": 1,
  "run.id": "support-eval-v5",
  "case.id": "POLICY-017",
  "attempt.id": "POLICY-017-attempt-1",
  "evaluation.id": "eval-judge-v2-781",
  "metric.name": "factualCorrectness",
  "metric.status": "FAIL",
  "metric.score": 0.25,
  "rubric.version": "support-rubric-v3",
  "judge.model": "judge-model-v2",
  "judge.prompt.version": "fact-check-v4",
  "evidence.answer.ref": "secure://evidence/answer/8f31",
  "evidence.context.ref": "secure://evidence/context/31",
  "evidence.reference.ref": "artifact://policy/policy-v3/refund-pro",
  "feedback.status": "REDACTED",
  "outcome": "QUALITY_FAIL"
}
~~~

### 11.1. Separate Execution Status and Quality Status

An evaluator can complete successfully while producing a FAIL verdict. This is not a technical error. Record execution.status=COMPLETED and quality.status=FAIL separately, or use an equivalent schema.

If the judge times out, record an evaluation error/NOT_EVALUATED. Do not record quality FAIL if there is no verdict.

### 11.2. Aggregate Run Summary

The run completion event should record defined counts: selected, completed, pass, fail, not evaluated, technical error, skipped, coverage, duration, and report ref. Record the numerator/denominator policy or aggregation version so rates are not misinterpreted.

Do not log a list of thousands of case IDs in a single event; store a report artifact ref and an appropriate query/index.

## 12. Error Logging and Exception Taxonomy

Error logs must be sufficient to classify and investigate issues, without dumping full exception payloads uncontrollably.

An error event should include:

- event.name and stage.
- error.type (standardized class/category).
- stable error.code.
- error.retryable boolean or status.
- sanitized error.message.safe.
- attempt.number and remaining retry budget if applicable.
- duration.ms, provider/model/tool.
- Trace/correlation IDs.
- Stack trace where appropriate and according to retention/access policy.

### 12.1. Error Classification

| Category | Example | Suggested Log Level |
| --- | --- | --- |
| Input validation | Invalid schema/input | WARN |
| Expected business denial | Tool authorization DENY per policy | INFO |
| Quality failure | Answer factual FAIL | WARN/INFO depending on severity |
| Transient dependency | 429/503/temporary timeout | WARN |
| Retry exhausted | Retry budget exhausted | ERROR |
| Configuration/security | Missing credential, misconfigured permission | ERROR |
| Persistence/integrity | Evidence write failure/digest mismatch | ERROR |
| Cancellation | Run canceled on request | INFO/WARN |

Levels are guidelines; service policy decides. Do not emit ERROR for every quality FAIL case when this is a normal test outcome in a large batch. Summaries/gates evaluate quality; error logs should focus on execution incidents.

### 12.2. Do Not Log Verbatim Exception Messages If They May Contain Secrets

SDK exceptions can contain URL queries, request headers, bodies, or inputs. Standardize error code/type; displayed messages must pass through a sanitizer. Stack traces may need to be kept in a restricted sink, and libraries must be checked for whether they embed sensitive payloads.

### 12.3. Retry Events Need Parent Correlation

Each retry logs attempt number, error code, backoff duration, provider, call ID, and parent case attempt. Do not log API keys, raw headers, or full requests.

## 13. Safe Logging: What Data Must Not Be Logged by Default

AI requests can contain user content, internal documents, personal data, secrets, or tool results. A centralized log may be accessible by many systems and teams; therefore logs must generally be more minimal than the evidence store.

| Data | Default Policy |
| --- | --- |
| API keys, bearer tokens, passwords | Do not log |
| Authorization/Cookie headers | Do not log |
| Raw prompt and conversation history | Do not log by default |
| Raw retrieved chunks/context | Do not log by default |
| Full model response | Store in access-controlled evidence if permitted |
| Tool arguments | Allowlist/sanitize or secure ref |
| Email, phone, account identifiers | Redact/pseudonymize |
| Document IDs | Evaluate sensitivity; may pseudonymize |
| Model/provider/version | May log if non-sensitive |
| Token counts/latency/status | Usually safe to log |
| Evidence refs | Log only opaque refs, not bearer URLs |

### 13.1. Allowlist Is Better Than Blocklist

A blocklist tries to strip known sensitive fields but easily misses new ones. An allowlist emits only approved fields for that event. For example, a model event only accepts provider, model, token counts, duration, status, and evidence ref.

### 13.2. Redaction Before Serialization

The correct order:

1. Construct the event object from approved fields.
2. Normalize/sanitize permitted values.
3. Apply redaction/pseudonymization.
4. Serialize to JSON.
5. Send to the sink.

Do not serialize a raw payload and hope a downstream pipeline strips all secrets. A copy may already have been sent to a collector before redaction.

### 13.3. Redaction Is Not Just Regex

Regex can miss newly formatted tokens or falsely match normal data. Use typed fields, schema allowlists, and secret detection at boundaries. Pseudonymization must use a securely managed secret/key; do not use a plain hash of an email/phone as an identifier if it can be brute-forced.

### 13.4. Log Injection

Serialize fields using a standard JSON encoder. Do not concatenate user input into log prefixes/suffixes; strip or encode control characters if messages are rendered in a terminal. Prevent inputs from forging fake log lines or executable markup in viewers.

## 14. SLF4J: Emitting Structured Fields from Java

With SLF4J 2.x, the fluent logging API allows adding key-value pairs. The encoder/backend must be configured to output these key-value pairs as JSON fields.

Example:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class ModelCallLogger {

    private static final Logger log =
            LoggerFactory.getLogger(ModelCallLogger.class);

    public void completed(
            String runId,
            String caseId,
            String attemptId,
            String modelCallId,
            String provider,
            String model,
            long durationMs,
            Integer inputTokens,
            Integer outputTokens,
            String outcome) {

        var event = log.atInfo()
                .addKeyValue("event.name", "ai.model.call.completed")
                .addKeyValue("event.version", 1)
                .addKeyValue("run.id", runId)
                .addKeyValue("case.id", caseId)
                .addKeyValue("attempt.id", attemptId)
                .addKeyValue("model.call.id", modelCallId)
                .addKeyValue("ai.provider", provider)
                .addKeyValue("ai.model", model)
                .addKeyValue("duration.ms", durationMs)
                .addKeyValue("outcome", outcome);

        if (inputTokens != null) {
            event.addKeyValue("usage.input_tokens", inputTokens);
        }
        if (outputTokens != null) {
            event.addKeyValue("usage.output_tokens", outputTokens);
        }

        event.log("AI model call completed");
    }
}
~~~

### 14.1. Why Are Token Fields Nullable?

If the provider does not return usage, null or NOT_PROVIDED represents missing data. Do not pass 0 because 0 means usage was actually zero. Choose one consistent convention for the schema.

### 14.2. Do Not Put Payloads in the Message

Avoid:

~~~java
log.info("Model request: {}", request);
log.debug("Model response: {}", response);
~~~

Use an event logger that accepts allowlisted metadata. If raw evidence is needed, write it via an access-controlled evidence service, then log the artifact ref.

### 14.3. Logger Helpers Should Not Swallow Application Errors

Logging failures should not fail a business operation if policy allows fallback, but audit-critical events must not be silently dropped either. Distinguish best-effort operational logs from audit events that require durability. For audit-critical records, use a durable event/outbox mechanism rather than relying on a single application log line.

## 15. MDC and Correlation Context

MDC (Mapped Diagnostic Context) helps attach fields to log events within a scope, such as a request ID or run ID.

Synchronous example:

~~~java
import org.slf4j.MDC;

public final class EvaluationCaseRunner {

    public void runCase(
            String runId,
            String caseId,
            String attemptId) {

        try (var run = MDC.putCloseable("run.id", runId);
             var testCase = MDC.putCloseable("case.id", caseId);
             var attempt = MDC.putCloseable("attempt.id", attemptId)) {

            // Logs inside this scope can inherit correlation fields.
            processCase(caseId);
        }
    }

    private void processCase(String caseId) {
        // Retrieval, model call, tool, and evaluation.
    }
}
~~~

This is a simple scope example. For nested MDC keys with previous values that need restoring, check the semantics of your SLF4J version or capture/restore context explicitly.

### 15.1. MDC Does Not Propagate Automatically Across All Threads

When a task switches to an executor or reactive scheduler, MDC can be lost. Do not fix this by casually using InheritableThreadLocal; thread pools reuse threads and can leak context between requests.

Use context propagation supported by Micrometer Context Propagation/OpenTelemetry or an executor wrapper that captures and restores context. Test by actually switching threads and verifying context is neither missing nor mixed.

### 15.2. Clean Up Context After Each Request

Leftover context can attach the wrong case ID to the next request's logs. Always use scopes/try-finally or context snapshot restoration. Never put values and forget to remove them.

### 15.3. Trace Context and MDC

Trace ID/span ID are typically bridged into MDC by instrumentation/configuration. Do not copy a fake trace ID yourself. Verify that the logger pattern/JSON encoder outputs trace correlation fields with the right names and format.

## 16. Logback and JSON Output

A logger with key-value pairs is only useful if the backend outputs them as structured fields. If the backend merely appends them to the message string, querying benefits are diminished.

A common choice is Logback combined with a JSON encoder. Illustrative configuration using Logstash Logback Encoder:

~~~xml
<configuration>
    <appender name="JSON_CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder class="net.logstash.logback.encoder.LogstashEncoder"/>
    </appender>

    <logger name="com.example.ai" level="INFO"/>

    <root level="INFO">
        <appender-ref ref="JSON_CONSOLE"/>
    </root>
</configuration>
~~~

The encoder library must be added according to the project's dependency management. Actual configuration should be placed in logback-spring.xml if Spring profile/property resolution is needed.

### 16.1. Verify Actual JSON Output

Do not just read XML and assume structured logging is working. Emit a test event and verify that the output is a JSON object, event.name is a separate field, duration/tokens preserve numeric types, and MDC fields are output properly.

### 16.2. Spring Boot Structured Logging

Recent Spring Boot versions support built-in structured logging formats. Capabilities and property names depend on the version. Check the documentation for your exact Spring Boot version before using it. Do not configure multiple encoders simultaneously in a way that causes nested serialization or duplicated fields.

### 16.3. Do Not Log to Production Console Without a Collector Policy

Console JSON is often collected by container platforms, but retention, access, transport encryption, parsing failures, and backpressure must be defined. Local development can use console; production requires a managed sink/collector.

## 17. Sampling, Volume, and Logging Cost

An evaluation run can have thousands of cases; each case has retrieval, model, tool, and evaluator events. Logging every event at DEBUG with payloads can produce huge volume and increase storage/indexing cost.

### 17.1. Choosing Events Based on Need

| Event | Suggested Policy |
| --- | --- |
| Run started/completed | Always log |
| Case completed/failed | Log case summary or write to report store |
| Model call success | Log metadata; traffic sampling if volume is high |
| Model call failure | Log enough to investigate, with rate limiting |
| Retry event | Log attempt/reason, can aggregate during bursts |
| Raw prompt/context | Do not log by default |
| Security/authorization denial | Log according to audit/security policy |
| DEBUG internal details | Enable only with bounded time and scope |

### 17.2. Do Not Sample Away Audit-Critical Events

Sampling success logs can reduce volume; however, audit/security events, release decisions, critical failures, and durable evaluation outcomes may need full capture. Clearly define which events are sampled and which are mandatory.

### 17.3. Rate Limiting and Suppression

When a provider returns 429 thousands of times, logging a full stack trace per request can overload the logging system. Repeated detail logs can be rate-limited, while counters/metrics and summary events remain so the incident scale is not hidden.

Record suppressed.count or periodic summaries if suppression is applied. Never let suppression hide the first occurrence, recovery event, or total error count.

### 17.4. Log Sampling vs. Trace Sampling

A trace may be dropped while error logs are still written. A success log may be sampled out while metrics still count everything. Document the sampling policy and do not infer that a missing log means an event did not occur.

## 18. Retention, Access Control, and Audit

Logs are often replicated to collectors, search indexes, archives, and backups. Once sensitive data enters a log, purging all copies is very difficult.

### 18.1. Separating Log Tiers

- Application operational logs: for debugging/operations, retained as needed.
- Security/audit logs: record authorization, policy changes, access, and release decisions.
- Evaluation evidence: stores answers/context/references with separate permissions.
- Metrics/traces: retention and sampling managed by the observability backend.

Do not force all data types into the same index with the same access permissions.

### 18.2. Access Control

Restrict who can search logs by environment/tenant and who can open evidence refs. A log containing an artifact reference must not become an indefinitely accessible bearer URL.

### 18.3. Retention and Data Deletion

Define retention based on purpose and sensitivity. When evidence expires, logs can retain minimal valid metadata with an EXPIRED status; do not retain raw content or digests/refs to circumvent deletion requirements. If a legal hold/audit retention applies, it must follow an approved policy.

### 18.4. Clocks and Timestamps

Use UTC, synchronize host/container clocks, and store both event timestamp and ingestion timestamp if pipelines can lag. Clock skew between services can make event ordering look wrong. Trace spans help analyze parent-child relationships but cannot fix all clock skew.

## 19. Log Schema and Contract Testing

Logging is part of the operational interface. If field names change silently, dashboards and alerts can break while unit tests stay green.

### 19.1. Schema Registry or JSON Schema

A JSON Schema can be defined for each event type. Simplified example:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "AiModelCallCompleted",
  "type": "object",
  "required": [
    "timestamp",
    "level",
    "event.name",
    "event.version",
    "ai.provider",
    "ai.model",
    "duration.ms",
    "outcome"
  ],
  "properties": {
    "event.name": {
      "const": "ai.model.call.completed"
    },
    "event.version": {
      "type": "integer",
      "const": 1
    },
    "ai.provider": {
      "type": "string",
      "minLength": 1
    },
    "ai.model": {
      "type": "string",
      "minLength": 1
    },
    "duration.ms": {
      "type": "number",
      "minimum": 0
    },
    "usage.input_tokens": {
      "type": "integer",
      "minimum": 0
    },
    "usage.output_tokens": {
      "type": "integer",
      "minimum": 0
    },
    "outcome": {
      "enum": ["SUCCESS", "FAILURE", "UNKNOWN"]
    }
  },
  "additionalProperties": true
}
~~~

JSON Schema allows dotted keys, though Java map/object models may require mapping conventions. Organizations may choose nested objects over dotted keys; what matters is keeping the contract consistent.

### 19.2. Checking Required Fields and Types

A test should verify:

- Event name/version are correct.
- Timestamp is parseable.
- Duration and token counts are numeric.
- Outcome belongs to the enum.
- IDs are attached to the right case/attempt.
- Secrets/raw content do not appear.
- Evidence refs match an accepted format.

### 19.3. Checking Backward Compatibility

Consumers may depend on field names. Adding optional fields is usually less risky than renaming fields or changing types. For breaking changes, increment event version and support migration in consumers.

## 20. Java: Creating an Allowlisted Event Record

Instead of passing a large request object to a logger, create an event DTO containing only approved fields.

~~~java
import java.time.Instant;
import java.util.Objects;

public record ModelCallCompletedEvent(
        Instant timestamp,
        String eventName,
        int eventVersion,
        String runId,
        String caseId,
        String attemptId,
        String modelCallId,
        String provider,
        String model,
        long durationMs,
        Integer inputTokens,
        Integer outputTokens,
        String outcome,
        String evidenceRef) {

    public ModelCallCompletedEvent {
        Objects.requireNonNull(timestamp);
        Objects.requireNonNull(eventName);
        Objects.requireNonNull(provider);
        Objects.requireNonNull(model);
        Objects.requireNonNull(outcome);

        if (durationMs < 0) {
            throw new IllegalArgumentException("durationMs must be >= 0");
        }
        if (inputTokens != null && inputTokens < 0) {
            throw new IllegalArgumentException("inputTokens must be >= 0");
        }
        if (outputTokens != null && outputTokens < 0) {
            throw new IllegalArgumentException("outputTokens must be >= 0");
        }
    }
}
~~~

This DTO has no prompt, answer, headers, or tool arguments. This is a type-level allowlist. Adding sensitive fields requires a schema/privacy review before changing it.

### 20.1. Logger for the Event DTO

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class AiStructuredEventLogger {

    private static final Logger log =
            LoggerFactory.getLogger(AiStructuredEventLogger.class);

    public void modelCallCompleted(ModelCallCompletedEvent event) {
        var builder = log.atInfo()
                .addKeyValue("event.name", event.eventName())
                .addKeyValue("event.version", event.eventVersion())
                .addKeyValue("run.id", event.runId())
                .addKeyValue("case.id", event.caseId())
                .addKeyValue("attempt.id", event.attemptId())
                .addKeyValue("model.call.id", event.modelCallId())
                .addKeyValue("ai.provider", event.provider())
                .addKeyValue("ai.model", event.model())
                .addKeyValue("duration.ms", event.durationMs())
                .addKeyValue("outcome", event.outcome());

        if (event.inputTokens() != null) {
            builder.addKeyValue("usage.input_tokens", event.inputTokens());
        }
        if (event.outputTokens() != null) {
            builder.addKeyValue("usage.output_tokens", event.outputTokens());
        }
        if (event.evidenceRef() != null) {
            builder.addKeyValue("evidence.ref", event.evidenceRef());
        }

        builder.log("AI model call completed");
    }
}
~~~

This snippet requires the SLF4J 2.x fluent API and a backend/encoder that supports key-value pairs. If the project uses SLF4J 1.7, use a compatible API or upgrade dependencies via the Spring Boot BOM; do not mix multiple SLF4J versions.

## 21. JUnit: Testing Schema, Redaction, and Correlation

The test below illustrates testing the event DTO. It does not replace testing the actual JSON output of the encoder.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.Arrays;
import org.junit.jupiter.api.Test;

class ModelCallCompletedEventTest {

    @Test
    void eventContainsOnlyApprovedMetadata() {
        var event = new ModelCallCompletedEvent(
                Instant.parse("2026-05-18T10:00:00Z"),
                "ai.model.call.completed",
                1,
                "run-1",
                "case-1",
                "attempt-1",
                "model-call-1",
                "provider-a",
                "model-a",
                842,
                120,
                45,
                "SUCCESS",
                "secure://evidence/answer-1");

        assertEquals("ai.model.call.completed", event.eventName());
        assertEquals(1, event.eventVersion());
        assertEquals("run-1", event.runId());
        assertEquals("case-1", event.caseId());
        assertEquals("attempt-1", event.attemptId());
        assertEquals(842, event.durationMs());

        var fields = Arrays.stream(
                ModelCallCompletedEvent.class.getRecordComponents())
                .map(component -> component.getName())
                .toList();

        assertFalse(fields.contains("prompt"));
        assertFalse(fields.contains("rawResponse"));
        assertFalse(fields.contains("authorizationHeader"));
    }

    @Test
    void negativeDurationIsRejected() {
        assertThrows(IllegalArgumentException.class, () ->
                new ModelCallCompletedEvent(
                        Instant.now(),
                        "ai.model.call.completed",
                        1,
                        "run-1",
                        "case-1",
                        "attempt-1",
                        "model-call-1",
                        "provider-a",
                        "model-a",
                        -1,
                        null,
                        null,
                        "SUCCESS",
                        null));
    }

    @Test
    void missingUsageIsNotConvertedToZero() {
        var event = new ModelCallCompletedEvent(
                Instant.now(),
                "ai.model.call.completed",
                1,
                "run-1",
                "case-1",
                "attempt-1",
                "model-call-1",
                "provider-a",
                "model-a",
                100,
                null,
                null,
                "SUCCESS",
                null);

        assertNull(event.inputTokens());
        assertNull(event.outputTokens());
    }
}
~~~

### 30.1. Example Test for Redaction Before Logging

If a sanitizer exists, test it with inputs containing secrets and verify the output is masked:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SafeLogValueTest {

    @Test
    void authorizationHeaderIsNeverReturned() {
        var safe = SafeLogValue.sanitizeHeader(
                "Authorization",
                "Bearer top-secret-token");

        assertEquals("[REDACTED]", safe);
        assertFalse(safe.contains("top-secret-token"));
    }
}
~~~

SafeLogValue is a helper that should be implemented according to the project's allowlist/header policy. You should not rely on a single generic regex to sanitize every object.

## 22. Investigating Regressions with Structured Logs

Suppose factual correctness drops after a prompt upgrade. Investigate in this order:

1. Open ai.evaluation.run.completed and inspect the dataset, rubric, counts, and report ref.
2. Find ai.evaluation.completed events with quality.status=FAIL or verdict FAIL.
3. Grab run.id, case.id, and attempt.id.
4. Look up ai.prompt.assembled to find the prompt version/digest.
5. Look up ai.retrieval.completed and context assembly metadata.
6. Look up model call completed/failed events by attempt ID.
7. Look up tool events if the case uses tools.
8. Open evidence refs for actual answer, effective context, and reference.
9. Use trace ID/span ID if available to analyze latency.
10. Compare against the baseline run for the same case.

### 22.1. Illustrative Query

Query syntax depends on the log backend. Filtering logic should be equivalent to:

~~~text
event.name = "ai.evaluation.completed"
AND run.id = "support-eval-v5"
AND case.id = "POLICY-017"
AND metric.status = "FAIL"
~~~

From that event, grab attempt.id to find other events for the same attempt. If the log backend supports nested JSON fields, query by field; do not search by matching full message strings.

### 22.2. Investigating Latency Spikes

- Find model call events with high duration.ms.
- Group by provider/model/operation.
- Check retry count and error code.
- Open traces to see whether time was spent in the model, retrieval, or tool.
- Cross-check input/output tokens and prompt version.
- Compare against a baseline under the same load conditions.

Per-call log events help investigate a single case; histogram metrics are the proper source for system-wide p95/p99 calculations.

### 22.3. When Logs and Traces Do Not Match

A log may be recorded while a trace is sampled out; or a trace may have spans while a log event is sampled. Check sampling/collector policies and correlation context. Never conclude an event did not occur simply because one of the two is missing.

## 23. Common Anti-Patterns

**Logging full prompts/responses at DEBUG.** Log levels are not a data protection mechanism.

**Logging only free-form messages.** Hard to query and the schema is unstable.

**Putting case IDs/trace IDs into metric labels.** Causes high cardinality and unnecessary cost.

**Generating trace IDs manually.** Breaks distributed tracing semantics and fails to link with real spans.

**Logging success=false for every kind of failure.** Fails to distinguish technical errors, quality FAILs, and expected authorization denials.

**Logging token usage as 0 when the provider does not return it.** Turns missing data into incorrect metrics.

**Logging tool arguments via toString().** Can expose personal data, tokens, or transaction details.

**Logging document chunks in retrieval events.** Increases volume and leaks corpus content.

**Using MDC without restoring it.** Can attach the wrong run/case to another request's logs.

**Swallowing logging exceptions on audit-critical paths.** Loses audit trails for critical events.

**Rate-limiting all errors without summaries.** Hides the scale of an incident.

**Using logs to compute p95.** Log sampling and event loss skew percentiles; use histogram metrics.

**Not versioning event schemas.** Consumers may misread fields after a deployment.

**Logging signed URLs.** Can turn log search into an unintended artifact access path.

## 24. Lab: Building Structured Logging for a Spring AI Pipeline

**Scenario:** A policy support chatbot uses Spring AI, RAG, and the getOrderStatus tool. An evaluation run has 100 cases. The team wants to investigate quality FAILs and latency without storing raw prompts/context in the log index.

### Part A — Design the Event Contract

Define event names for request, prompt assembly, retrieval, model call, tool, evaluation, and run summary. Specify field types, event version, required/optional fields, and error taxonomy.

**Output:** An event catalog and JSON Schema for at least model call, retrieval, and evaluator events.

### Part B — Add Correlation IDs

Propagate run/case/attempt IDs across stages. Link modelCallId/toolCallId/evaluationId. Obtain real trace/span IDs if available. Verify async boundaries neither drop nor mix MDC.

**Output:** Log events filterable by a single attempt.

### Part C — Safe Logging

Create an allowlist for each event. Do not log prompts, answers, raw chunks, authorization headers, or tool arguments. Store evidence in a secure artifact store if policy allows, and log opaque refs and digests. Test for log injection.

**Output:** A privacy policy and redaction tests.

### Part D — Structured JSON Output

Configure the SLF4J/Logback encoder or the structured logging of your Spring Boot version. Emit one model event and one retrieval event, and verify JSON fields, types, and correlation.

**Output:** JSON logs queryable by event.name/provider/run.id.

### Part E — Investigate Simulated Failures

Simulate:

- A model call returning 429 then succeeding on retry.
- Retrieval returning an empty result.
- A tool authorization DENY per policy.
- An evaluator completing with quality FAIL.
- A judge timeout resulting in NOT_EVALUATED.
- A trace sampled out.
- Missing provider usage.

Verify events reflect the accurate outcome without lumping every situation into ERROR.

**Output:** An incident timeline and investigation query guide.

### Part F — Testing and Operations

Test event schema, required fields, numeric types, redaction, correlation, retention, sampling, and suppression. Create separate metric dashboards for latency/errors/retries; use logs to drill down.

**Output:** A logging contract, JUnit tests, and an investigation runbook.

### Acceptance Checklist

- [ ] Event names are stable and versioned.
- [ ] Log records contain UTC timestamp, service, environment, level, and event name.
- [ ] Run/case/attempt IDs are propagated across stages.
- [ ] Trace/span IDs come from the actual tracing context.
- [ ] Prompt template version/digest is logged without logging raw prompts.
- [ ] Retrieval results and effective context are distinguished.
- [ ] Model provider/model/usage/duration/status are logged accurately.
- [ ] Tool schema/authorization/result refs are logged safely.
- [ ] Evaluator execution status is separated from quality verdict.
- [ ] Unknown usage is not converted to zero.
- [ ] Secrets and raw sensitive payloads do not appear.
- [ ] MDC/context is restored across async/thread boundaries.
- [ ] JSON encoder emits fields with proper types.
- [ ] Event schemas have contract tests.
- [ ] Sampling does not drop audit-critical events.
- [ ] Suppression includes a summary/count and does not hide the first/recovery event.
- [ ] Retention/access control is defined.
- [ ] Histogram metrics are used for p95/p99.
- [ ] Report/evidence refs have separate access control.
- [ ] Log queries support investigation by run/case/attempt.

### Self-Check Questions

1. How does structured logging differ from free-form log strings?
2. Why do logs not replace metrics, traces, or evidence artifacts?
3. How stable do event names and event versions need to be?
4. Why is an attempt ID different from a trace ID?
5. In what situations can MDC be lost or mixed up?
6. Why should raw prompts/context not be logged at DEBUG?
7. How does retrieved count differ from selected chunk count and effective context?
8. How should a policy-compliant tool authorization DENY be classified?
9. How does a judge timeout differ from a quality FAIL?
10. Why must token usage not be set to 0 when the provider does not return it?
11. When should an evidence ref be used instead of raw content?
12. Why is high log cardinality different from high metric cardinality?
13. How does log sampling differ from trace sampling?
14. Why is a suppression count needed when rate-limiting repeated errors?
15. How can you verify the actual JSON encoder rather than only checking Logback XML?
16. When is best-effort operational logging insufficient and a durable audit event required?
17. Why are logs not a suitable source for computing p95?
18. How do you trace from a factual FAIL back to the retrieval/context/answer of the exact attempt?

## 25. Summary

Structured logging turns Spring AI application activity into events with stable names, schemas, and correlation IDs. As a result, development teams can trace from run/case/attempt to prompt assembly, RAG retrieval, model calls, tool execution, and evaluator verdicts. Fields such as provider/model, duration, usage, status, error code, and evidence refs give logs investigative value without needing to contain raw payloads.

A sound logging design separates logs from metrics, traces, and evidence; separates technical outcomes from quality verdicts and authorization decisions; propagates correlation across async boundaries; versions event schemas; and applies allowlisting/redaction before serialization. Raw prompts, context, secrets, and tool arguments should not be logged by default. Sampling, rate limiting, retention, and access control must be designed per event category, especially for audit/security events.

When structured logs link with histogram metrics, trace spans, and access-controlled evidence artifacts, teams can investigate regressions, latency, and cost across versions of prompts, models, and pipelines. Crucially, each log event must accurately reflect what happened, explicitly note missing data, and avoid creating an illusion of full traceability when actual evidence has not been captured.

### References

- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html)
- [Spring Boot — Structured Logging](https://docs.spring.io/spring-boot/reference/features/logging.html#features.logging.structured)
- [SLF4J — Manual](https://www.slf4j.org/manual.html)
- [Logback — Architecture](https://logback.qos.ch/manual/architecture.html)
- [Logstash Logback Encoder](https://github.com/logfellow/logstash-logback-encoder)
- [Micrometer — Context Propagation](https://docs.micrometer.io/context-propagation/reference/)
- [OpenTelemetry — Logs](https://opentelemetry.io/docs/specs/otel/logs/)
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
