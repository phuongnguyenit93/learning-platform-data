# Distinguishing Basic Technical Logging from Observability and Evaluation

When integrating Spring AI, logs help development teams see that an AI task started, which provider it called, how it ended, and which error category occurred. Logs are valuable when investigating a specific request, yet logging entire prompts, responses, or headers for "easy debugging" can expose user data, secrets, and internal document contents.

Basic technical logging focuses on meaningful events in the request lifecycle: acceptance, prompt preparation, model invocation, retry/fallback, result parsing, and completion. Each event needs an identifier to tie log lines together, enough detail for diagnosis, and a policy stripping sensitive data. This forms the operational foundation; it does not replace metrics/tracing in Observability or output quality measurement in Evaluation.

This lesson explains how to design logging for Spring AI applications, choose log levels, emit structured events, correlate requests, handle logging in reactive applications, protect data, and clearly separate basic logging from Observability and Evaluation.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of logs in diagnosing Spring AI applications.
- Choose appropriate log levels for different events and errors.
- Design log events with operation ID, task, provider/model, and outcome.
- Log the ChatClient/ChatModel lifecycle without exposing prompts or responses.
- Correlate RAG, moderation, tool calling, and streaming steps under one operation.
- Understand MDC limitations in reactive flows and how to propagate correlation context.
- Standardize exception logging and avoid duplicate logging.
- Distinguish technical logs from metrics/traces and model quality evaluation.
- Establish appropriate redaction, retention, and log access controls.

## 1. What Problems Does Logging Solve?

When a user reports "the assistant isn't answering," the team needs to know how far the request progressed. Common questions include:

- Did the request pass authentication and policy checks?
- Which model profile did the task use?
- Were RAG, moderation, or tools invoked?
- Did the provider call succeed, time out, or hit a rate limit?
- Were there retries or fallbacks?
- Was the response parsed and validated successfully?
- Did the workflow finish, cancel, or exceed its deadline?

Technical logging records these events chronologically. A good log event answers "what happened, for which operation, at which stage, and with what outcome" without storing the entire conversation content.

### Example of a Useful Log Sequence

```text
INFO  ai.request.started operationId=op-7f31 task=answer modelProfile=chat-standard
INFO  ai.prompt.prepared operationId=op-7f31 messageCount=3 inputBytes=1840 templateVersion=answer-v4
INFO  ai.provider.completed operationId=op-7f31 provider=provider-a model=chat-model-x durationMs=1280 outcome=success
INFO  ai.response.validated operationId=op-7f31 schema=Answer valid=true
INFO  ai.request.completed operationId=op-7f31 durationMs=1462 outcome=success
```

These lines illustrate structured logging. The IDs, models, and durations are examples. The logs show which stages the request passed through without storing prompts or answers.

## 2. Choosing Log Levels

Log levels separate routine operational information from situations needing investigation.

| Level | When to Use | Spring AI Examples |
|---|---|---|
| `ERROR` | Task cannot complete and requires attention | Mandatory workflow failed after exhausting retries; invalid provider config prevents the application from operating |
| `WARN` | Anomaly or degradation occurred, yet the system handled it | An attempt hit 429 and retried; fallback was triggered; an optional branch returned no result |
| `INFO` | Key lifecycle events useful in operations | AI request started/completed, provider/model profile selected, success/failure outcome |
| `DEBUG` | Details for development and controlled investigation | Orchestration step names, RAG chunk count, prompt template selection, mapping status |
| `TRACE` | Very deep detail, usually enabled temporarily | Internal execution trace or sanitized protocol details |

Do not log every provider call at `ERROR` simply because the model returned a policy refusal. A valid refusal can be an expected business outcome. Similarly, a retry succeeding after a transient failure can log `WARN` for the failed attempt and `INFO` for logical request completion.

### Avoiding Over-Logging

- Do not log an `INFO` entry for every token/chunk during streaming.
- Do not log stack traces for every invalid user input error.
- Do not log full requests/responses at `DEBUG` in production.
- Do not log the same exception at every layer and rethrow it; pick one boundary with full context.
- Use `DEBUG` or `TRACE` temporarily with an explicit time limit and scope.

## 3. Designing Structured Log Events

Log events should use stable event names and meaningful fields. Avoid logging only free-form sentences such as "AI call failed."

### Recommended Fields

| Field | Meaning | Example |
|---|---|---|
| `event` | Event name | `ai.provider.completed` |
| `operationId` | Business operation identifier | `op-7f31` |
| `requestId` | HTTP request identifier if distinct from operation | `req-a91c` |
| `task` | Task category | `answer`, `summarize`, `classify` |
| `stage` | Stage being logged | `prompt`, `provider`, `validation` |
| `provider` | Selected provider | `provider-a` |
| `modelProfile` | Application-managed profile | `chat-standard` |
| `model` | Model/deployment if permitted to log | `chat-model-x` |
| `outcome` | Result | `success`, `failed`, `cancelled` |
| `durationMs` | Stage or operation duration | `1280` |
| `attempt` | Attempt number when retrying | `2` |
| `errorType` | Normalized error category | `RATE_LIMITED` |
| `templateVersion` | Prompt template version | `answer-v4` |

Not every event needs every field. Keep the schema consistent while emitting only the fields meaningful for that event.

### Key-Value Logging with SLF4J

Basic example:

```java
private static final Logger log =
    LoggerFactory.getLogger(AiAnswerService.class);

public void recordProviderSuccess(
        String operationId,
        String provider,
        String modelProfile,
        long durationMs) {

    log.info(
        "ai.provider.completed operationId={} provider={} modelProfile={} durationMs={} outcome={}",
        operationId,
        provider,
        modelProfile,
        durationMs,
        "success"
    );
}
```

This is key-value logging inside the message. If your logging pipeline uses a JSON encoder, fields should be emitted as separate JSON properties for easy querying. Avoid manually building JSON via string concatenation, which easily breaks escaping and data types.

### Do Not Use Unstable IDs as Metric Tags

Operation IDs and request IDs are great in logs for finding a single task. They are unsuitable as metric tags because they cause very high cardinality. Logs and metrics serve different storage and query purposes; never copy all log fields verbatim into metrics.

## 4. Correlating Events with an Operation ID

An AI request may cross controllers, services, RAG, moderation, multiple models, and tools. You need a stable identifier to connect events belonging to the same task.

### Distinguishing Request ID and Operation ID

- `requestId`: identifies a single HTTP request.
- `operationId`: identifies a business task that may span multiple steps or background jobs.
- `traceId`: identifies a distributed trace when the application uses tracing.

One HTTP request may start an operation; a background operation may continue after the HTTP request ends. These three IDs do not necessarily have to be identical.

### Generating IDs on the Backend

If a client sends a correlation ID, do not trust it as the sole internal identifier. You can store the client-supplied value in a separate field after bounding its length and character set, while generating an internal operation ID on the backend. Avoid placing arbitrary unvalidated client strings directly into logs, which risks log injection or oversized entries.

Example servlet filter:

```java
@Component
public class OperationIdFilter extends OncePerRequestFilter {
    private static final String HEADER = "X-Operation-Id";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        String operationId = UUID.randomUUID().toString();
        MDC.put("operationId", operationId);
        response.setHeader(HEADER, operationId);

        try {
            filterChain.doFilter(request, response);
        } finally {
            MDC.remove("operationId");
        }
    }
}
```

This example targets Spring MVC/Servlet. If the application already has a filter or tracing instrumentation creating correlation IDs, reuse the existing mechanism rather than layering overlapping IDs. Calling `MDC.remove` in `finally` prevents prior request data from leaking to another request when threads are reused.

### MDC and Reactive Applications

MDC relies on thread-local storage. In WebFlux/Reactor, a single request may hop across threads; therefore do not assume MDC values automatically follow the publisher.

You can store the ID in Reactor Context:

```java
public Mono<Void> filter(
        ServerWebExchange exchange,
        WebFilterChain chain) {

    String operationId = UUID.randomUUID().toString();
    exchange.getResponse().getHeaders()
        .set("X-Operation-Id", operationId);

    return chain.filter(exchange)
        .contextWrite(context -> context.put("operationId", operationId));
}
```

In a reactive service, read context inside the publisher:

```java
return Mono.deferContextual(context -> {
    String operationId = context.getOrDefault("operationId", "unknown");
    log.info("ai.request.started operationId={} task={}",
        operationId, "answer");
    return performAiCall();
});
```

Reactor Context does not automatically turn into MDC. If MDC is required by your logging pattern, use context propagation compatible with your Spring/Reactor stack or set MDC within a tight scope and clear it in `finally`. Passing the operation ID as an explicit parameter is often easier to read and test.

## 5. Logging the Lifecycle of a Spring AI Call

A chat invocation may emit the following events:

```mermaid
flowchart TD
    A[Request accepted] --> B[Input validated]
    B --> C[Prompt prepared]
    C --> D[Provider call started]
    D --> E{Provider outcome}
    E -->|Success| F[Response parsed]
    E -->|Retryable failure| G[Retry / fallback]
    G --> D
    E -->|Final failure| H[Request failed]
    F --> I[Output validated]
    I --> J[Request completed]
```

At each milestone, log just enough detail:

- `ai.request.started`: operation ID, task, and chosen model profile.
- `ai.input.validated`: input type, size, and outcome; no raw content.
- `ai.prompt.prepared`: message count, byte/token estimate, and template version.
- `ai.provider.started`: provider/model profile and attempt number.
- `ai.provider.completed`: duration, status, and usage metadata if present.
- `ai.provider.failed`: normalized error type, safe status code, and attempt.
- `ai.response.validated`: output schema/version and validation outcome.
- `ai.request.completed`: total duration and final outcome.

You do not have to emit a log line for every tiny step. Pick enough milestones to tell where a request stopped while keeping log volume reasonable.

### Example Service Using ChatClient

```java
@Service
public class AiAnswerService {
    private static final Logger log =
        LoggerFactory.getLogger(AiAnswerService.class);

    private final ChatClient chatClient;

    public AiAnswerService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(String question, String operationId) {
        long startedAt = System.nanoTime();
        log.info("ai.request.started operationId={} task={}",
            operationId, "answer");

        try {
            ChatResponse response = chatClient.prompt()
                .user(question)
                .call()
                .chatResponse();

            long durationMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - startedAt);

            log.info(
                "ai.provider.completed operationId={} durationMs={} outcome={}",
                operationId, durationMs, "success");

            String content = response.getResult().getOutput().getText();
            log.info("ai.request.completed operationId={} durationMs={} outcome={}",
                operationId, durationMs, "success");
            return content;
        } catch (RuntimeException error) {
            long durationMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - startedAt);
            log.warn(
                "ai.request.failed operationId={} durationMs={} errorType={}",
                operationId,
                durationMs,
                error.getClass().getSimpleName());
            throw error;
        }
    }
}
```

This example illustrates a synchronous call. Add imports and null/validation handling according to your application's response contract. `ChatResponse`/output accessors may vary by API version; use the accessors matching your installed dependency. This snippet avoids logging question text, response text, or exception messages since they may carry sensitive data.

In production code, avoid emitting two redundant success events unless needed. You might log `ai.provider.completed` at the model-invocation layer and `ai.request.completed` at the use-case layer to distinguish provider execution from business completion.

## 6. Logging Useful Provider Errors

When a provider call fails, logs need enough information to classify the failure without exposing the request.

Useful fields typically include:

- Provider/model profile.
- Attempt number and whether fallback occurred.
- HTTP status or normalized error code if available.
- Error category such as `RATE_LIMITED`, `TIMEOUT`, `AUTHENTICATION`, `INVALID_REQUEST`.
- Duration and remaining deadline if tracked by the application.
- Provider request ID if supplied in the response and permitted to store.

### Example Distinguishing Failures

```java
log.warn(
    "ai.provider.failed operationId={} provider={} attempt={} errorType={} status={}",
    operationId,
    provider,
    attempt,
    failureKind,
    statusCode
);
```

For unrecoverable errors that fail the operation, the application boundary can log `ERROR` once with the operation ID and error category. Lower layers can propagate the exception upward without repeatedly logging the same stack trace.

### Never Log Exception Messages by Default

Exception messages can contain URL query strings, request bodies, model inputs, response fragments, or headers. Review before logging `error.getMessage()` or full exceptions. When stack traces are required, send them to restricted-access logs with proper redaction and only at a boundary that has full context.

## 7. Logging for RAG, Moderation, and Tool Calling

A Spring AI task may traverse multiple components. Stage-based logging shows which steps ran without capturing full payloads.

### RAG

Safe to log:

- Retrieval query count.
- Returned chunk/document count.
- Vector store profile and duration.
- Whether metadata filters were applied.
- Context token estimate.
- Outcome when no documents are found.

Avoid logging raw document text, private content, or sensitive source ID lists. If source references are needed for investigation, use internal IDs with proper access control and retention.

### Moderation

Safe to log:

- Input/output moderation stage.
- Provider/model profile.
- High-level outcome such as `allowed`, `flagged`, `unavailable`.
- Category code if policy allows storing it.
- Duration and error type.

Do not log raw content or infer sensitive user attributes from moderation results. Keep logs at the required processing-status level.

### Tool Calling

Log allowlisted tool names, operation ID, duration, success/failure, and error category. Never log tool arguments or results containing account details, tokens, or customer data. Tool execution is a business boundary; logging that the model proposed a tool call does not imply the backend authorized executing it.

## 8. Logging for Streaming

Streaming has a different lifecycle than request-response. Do not emit one log line per chunk, as it creates massive log volume and inflates ingestion costs.

Log key milestones instead:

- `ai.stream.started`.
- `ai.stream.first_chunk` or a first-byte event if needed.
- `ai.stream.completed`.
- `ai.stream.failed`.
- `ai.stream.cancelled` when the client disconnects.

You can record duration, total chunk count, byte count, or token usage when available. Never log chunk text. If stream debugging is needed, use a synthetic test fixture or time-bounded sampling with redaction.

### Distinguishing Stream Errors from Cancellation

A client disconnect can trigger cancellation without indicating a provider failure. Logging `cancelled` separately avoids miscounting disconnects as model errors. If a provider stream errors after delivering partial chunks, record the sent chunk count and outcome; never log chunk content.

## 9. Structured Logging and JSON Format

Plain text logs are easy to read during development, whereas JSON logs shine when shipped to centralized systems because every field can be filtered and queried individually.

Illustrative JSON example:

```json
{
  "timestamp": "2026-11-28T10:15:30Z",
  "level": "INFO",
  "logger": "AiAnswerService",
  "event": "ai.provider.completed",
  "operationId": "op-7f31",
  "task": "answer",
  "provider": "provider-a",
  "modelProfile": "chat-standard",
  "durationMs": 1280,
  "outcome": "success"
}
```

JSON encoders are typically configured in the logging backend (such as Logback) via the appropriate dependency and appender. Never construct JSON by concatenating strings in individual log calls. Keep field names stable so dashboards and queries do not have to handle drifting schemas.

### Required and Optional Fields

You can standardize an internal schema:

- Required: timestamp, level, event, operation ID or request ID, outcome.
- Provider-specific: provider, model profile, attempt, status/error type.
- Task-specific: task, stage, template version.
- Usage-specific: input/output tokens if returned in provider metadata.
- Latency-specific: durationMs.

Do not fill inapplicable fields with empty strings; omit the field or use an explicit enum value such as `unknown` when meaningful.

## 10. Protecting Data and Preventing Log Injection

Prompts, completions, RAG context, tool arguments, and provider metadata may contain sensitive data. By default, log diagnostic metadata rather than content.

### Never Log the Following

- API keys, bearer tokens, cookies, or Authorization headers.
- Raw prompts, completions, or conversation histories.
- Personal data, account details, customer records, or business secrets.
- Full retrieved documents or tool arguments.
- URLs with query parameters containing tokens or signed URLs.
- Unvetted exception messages.

### Schema-Based Redaction

If certain content fields are genuinely needed for investigation:

1. Define which fields may be stored and for what purpose.
2. Strip secrets and unnecessary fields before logging.
3. Mask or hash identifiers per policy; hashing alone does not automatically anonymize data.
4. Restrict access permissions and retention duration.
5. Never use log redaction as an excuse to log full payloads.

### Preventing Log Injection

Never concatenate raw user input into an unescaped log structure. Use parameterized logging, enforce length bounds, and normalize control characters for externally supplied fields. With JSON encoders, ensure the encoder escapes characters properly; never hand-assemble JSON.

## 11. Log Retention and Access Controls

Logs can reveal sensitive operational details even without prompts or responses. Define:

- Which teams may read production logs.
- Who may access provider/security logs.
- Retention windows by log type and legal/business requirements.
- Procedures for exporting logs during incidents and purging copies.
- How log access is audited and protected against unauthorized modification.
- Whether dev/test environments ever use production data.

Do not keep debug logs indefinitely. General operational logs can typically be retained longer than detailed logs carrying higher risk of sensitive data. Retention rules must align with organizational and provider data policies.

## 12. Distinguishing Logging from Observability

Logging is a vital signal within Observability, yet it is not the entirety of Observability.

| Aspect | Basic Logging | Deep Observability |
|---|---|---|
| Data | Chronological event records | Combines logs, metrics, traces, and context |
| Question | What happened to this request? | Why does the system behave or perform the way it does right now? |
| Example | Provider call timed out on attempt 2 | p99 rose due to pool wait, retries, and provider latency on the critical path |
| Analysis | Look up operation ID and read events | Correlate traces, metrics, dependencies, and latency distributions |
| Tools | SLF4J/Logback and log collector | Micrometer, tracing/OpenTelemetry, dashboards, alerting |

Basic logging can record `durationMs` for a call to support troubleshooting. Deep Observability additionally requires time-series timers/histograms, percentiles, trace spans, context propagation, service maps, SLOs, and alerting. A single log line cannot replace a histogram or a distributed trace.

### Logs and Metrics Differ

- Logs capture individual discrete events and may carry an operation ID.
- Metrics aggregate counts/durations across bounded dimensions such as task, provider, and outcome.
- Never turn operation IDs, prompts, or user IDs into metric tags.
- Use logs to investigate one operation; use metrics to spot trends and blast radius.

### Logs and Traces Differ

Logs record that an event occurred. Traces represent parent/child relationships between steps and the duration of each span across services. An operation ID can help locate a trace when linked properly, yet logging an ID alone does not create distributed tracing.

## 13. Distinguishing Logging from Evaluation

Evaluation assesses model quality or behavior against defined criteria. It does not merely ask whether a request succeeded or failed.

| Logging | Evaluation |
|---|---|
| Logs `ai.request.completed outcome=success` | Evaluates whether the answer satisfies a rubric |
| Logs that output parsed cleanly | Evaluates whether content is complete and grounded |
| Logs moderation outcome | Evaluates policy coverage and false positive/negative rates on a test set |
| Logs model profile/version | Compares quality across models/profiles on the same dataset |
| Logs successful tool call | Evaluates whether the model chose the right tool and arguments |

An HTTP 200 response and a `success` log do not prove an answer is accurate, safe, or grounded. Evaluation requires datasets, rubrics, evaluators, human review, or appropriate scoring methods. Never treat success logs as automatic quality labels.

### How Can Logging Support Evaluation?

Logs can record model profile, prompt template version, task type, and outcome to help reproduce evaluation conditions. If inputs/outputs must be saved as an evaluation dataset, that is a separate data-governance decision requiring authorization, clear purpose, redaction, retention limits, and sampling procedures. Never convert all production logs into training/evaluation datasets automatically.

## 14. Common Logging Pitfalls in AI Applications

| Pitfall | Consequence | Correction |
|---|---|---|
| Logging full prompts/responses at INFO | Data leakage, bloated logs | Log metadata, sizes, and template versions |
| Logging API keys/headers while debugging | Credentials exposed | Redact and never dump raw request objects |
| Every layer logs the same exception | Duplicate stack traces, unclear origin | Pick one boundary for final error logging; lower layers add selective context |
| Using user/request IDs as metric tags | High cardinality | Keep IDs in logs/traces; use bounded tags for metrics |
| Using MDC in reactive code without propagation | Missing or wrong operation IDs | Use Reactor Context/context propagation or pass IDs explicitly |
| Logging every token in streams | Inflated cost and noise | Log start, first chunk, complete/error/cancel, and totals |
| Treating HTTP 200 as quality success | Misses wrong or ungrounded outputs | Separate transport outcome from evaluation results |
| Logging raw exception messages | Can expose URLs, prompts, or headers | Normalize error types/statuses and redact |
| Leaving TRACE enabled long-term in production | Higher cost and data risk | Enable temporarily with strict scope and retention |

## 15. Designing Logging for a Spring AI Feature

When adding logging to an AI feature, follow this sequence:

1. Identify lifecycle milestones with diagnostic value: accepted, prepared, provider started/completed, validated, and completed.
2. Generate or accept an operation ID on the backend and pass it across steps.
3. Choose stable event names, log levels, and field schemas.
4. Record provider/model profile, task, duration, attempt, and outcome where appropriate.
5. Never log raw prompts, responses, secrets, headers, or tool arguments.
6. For RAG/moderation/tools/streaming, log statuses and counts instead of payloads.
7. With WebFlux, propagate correlation context properly via Reactor Context or context propagation.
8. Normalize exceptions into error categories and avoid duplicate logging.
9. Configure structured logging, retention, and access permissions.
10. Use metrics/traces for trend/critical-path questions and Evaluation for quality questions.
11. Test redaction, correlation IDs, event outcomes, and cancellation.

## 16. Testing Logging

Logging must be tested too, especially around sensitive data and failure branches.

### What to Verify

- Operation ID is present in related events.
- Provider/model profile matches the routing decision.
- Success, failure, retry, fallback, and cancellation produce distinct outcomes.
- No prompt, completion, API key, or Authorization header appears in logs.
- Unfiltered exception messages are not written to logs.
- Streaming does not emit a log line per chunk.
- MDC is cleared after servlet requests.
- Reactive context is preserved across scheduler switches.
- Structured logs have consistent fields and data types.

### Testing Redaction

Use synthetic inputs containing sentinel strings such as `TEST_SECRET_DO_NOT_LOG` and assert that the sentinel never appears in captured logs. Never use real secrets in test data. For JSON logging, parse the output and verify sensitive fields are absent.

### Testing Failures and Cancellation

Simulate provider timeouts, 429s, 5xx errors, invalid requests, and stream cancellations. Verify logs carry the right event/error category without duplicate stack traces or payloads.

## Conclusion

Basic technical logging in Spring AI records critical request milestones: input validated, prompt prepared, provider/model called, retries/fallbacks occurred, response validated, and how the operation concluded. Logs need an operation ID, event name, outcome, and sufficient metadata while keeping raw prompts, completions, credentials, and sensitive data out.

Logging is one slice of the operational picture. Deep Observability combines logs with metrics and traces to explain behavior, latency, and component interactions. Evaluation uses dedicated datasets and criteria to measure model quality, groundedness, safety, or accuracy. Keeping these three purposes distinct keeps logs readable, safe, and diagnostic without turning them into a conversation archive or an unverified quality metric.
