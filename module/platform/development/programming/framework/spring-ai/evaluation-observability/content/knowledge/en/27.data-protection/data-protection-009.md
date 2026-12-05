# Testing Cases Where Sensitive Content Leaks into Error Messages

A Spring AI request can fail at many layers: input validation, vector store queries, calling `ChatModel`, calling tools, parsing structured output, calling an external evaluator, or writing results to a database. When an error occurs, frameworks/providers typically generate exceptions to help engineers investigate. Exception messages can contain URLs, request bodies, response fragments, prompts, retrieved documents, tool arguments, account references, or tokens. If the application returns the raw exception to the client, logs the full stack trace, or attaches bodies to traces, a technical error can become a data leakage path.

**Error testing must verify that sensitive content does not appear in any output channel, even when failures occur deep in the pipeline.** The application must translate internal errors into safe error codes and messages; keep technical diagnostics in access-controlled locations; filter data before writing logs/traces; and test synchronous, streaming, retry, fallback, async, and background job paths.

This lesson belongs to the **Data Protection** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevance criteria, fact checking, and RAG/tool calling testing; while also measuring metrics, traces, cost, and latency to detect causes of regressions across prompt, model, and pipeline versions. This lesson focuses on testing cases where sensitive content leaks into error messages, logs, and telemetry when an AI application fails.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify error paths that can carry PII, secrets, and business content.
2. Distinguish client-facing error messages from operational diagnostic details.
3. Normalize exceptions into safe error codes, messages, and correlation references.
4. Handle exceptions from Spring AI, model providers, vector stores, tools, and evaluators.
5. Avoid recording raw exceptions, request/response bodies, or prompts in logs/traces.
6. Protect validation errors, stack traces, streaming errors, and async failures.
7. Design structured, fail-closed redaction/sanitization.
8. Test response bodies, headers, logs, traces, metrics, retries, and exports using synthetic markers.
9. Use `MockMvc`/`WebTestClient` and test doubles to reproduce failures deep in the pipeline.
10. Investigate errors with correlation IDs without exposing additional data.

## 2. Why Are Error Messages a Data Boundary?

An error can be observed by many audiences: end users, API gateways, browsers, support engineers, on-call staff, log backends, tracing backends, alert notifications, and external monitoring services. Each channel has different audiences, retention, and access permissions.

For example, a provider returns HTTP 400 with a body containing an invalid prompt snippet. If code concatenates the response body into the exception message and the global exception handler returns the exception message to the client, provider body content escapes externally. If the logger records the full exception, the stack trace can carry that same message. If instrumentation records an exception event on the span, the tracing backend can receive that data too.

### 2.1. Error Channel Inventory

| Channel | Examples | Risk |
|---|---|---|
| **HTTP response** | JSON error body, headers, status text. | Callers receive prompts, PII, provider bodies, or stack traces. |
| **Application logs** | Exception messages, stack traces, structured fields. | Log readers see out-of-scope data. |
| **Trace events** | Exception type/message, span attributes. | Error content copied into telemetry backend. |
| **Metrics labels** | Error message or request identifier as label. | Increases cardinality and broadly exposes sensitive data. |
| **Gateway/proxy logs** | Request URI, body, upstream error. | Bodies/headers recorded at the infrastructure layer. |
| **Alert/notification** | Error snippet, trace link, ticket description. | Data sent to a broad recipient group. |
| **Streaming response** | SSE error event or partial output. | Client receives raw exception after stream has started. |
| **Async job status** | Failed job details, queue dead-letter payload. | Workers/operators see unnecessary raw content. |
| **Evaluation report** | Judge rationale, failed case excerpt. | Sensitive content pulled into reports/exports. |

### 2.2. Errors Are Not Only HTTP 500

Leaks can happen with 400 validation errors, 401/403, 404, 409, 429 provider rate limits, 502/503 upstream failures, timeouts, cancellations, or parse errors. Never assume only server errors need sanitization.

### 2.3. Exception Messages Are Untrusted Data

Messages can originate from libraries, providers, database drivers, tool backends, or user-controlled input. Never treat them as safe text simply because the exception was constructed in Java code. Treat exception messages as payloads needing classification before display or recording.

## 3. Types of Sensitive Content That Can Leak into Errors

| Type | Example fake markers | Possible locations |
|---|---|---|
| **PII** | `PERSON_MARKER_A71`, `EMAIL_MARKER_B82` | Validation messages, provider bodies, tool errors. |
| **Credentials** | `API_KEY_MARKER_C93`, `BEARER_MARKER_D04` | HTTP client exceptions, header dumps, config errors. |
| **Private documents** | `PRIVATE_DOC_MARKER_E15` | Vector stores, parser exceptions, retrieval errors. |
| **Conversation content** | `PROMPT_MARKER_F26`, `ANSWER_MARKER_G37` | Model requests/responses, judge errors. |
| **Business identifiers** | `ACCOUNT_MARKER_H48`, `ORDER_MARKER_J59` | Tool arguments, SQL exceptions, downstream responses. |
| **Internal configuration** | `INTERNAL_HOST_MARKER_K60` | Connection exceptions, stack traces, environment diagnostics. |
| **Security metadata** | JWT claims, session IDs, signed URLs | Authentication/authorization exceptions. |
| **Evaluation artifacts** | Gold answers, judge rationales, rubrics | Evaluator and report generation failures. |

Markers in the table are synthetic test data only. Never use real customer information to prove redaction.

## 4. Threat Model Across the Spring AI Pipeline

An AI request has many components that throw exceptions. Identify where raw content enters exceptions and where exceptions propagate.

| Component | Common errors | Data potentially exposed |
|---|---|---|
| **Ingress/controller** | JSON binding, validation, request size. | Input fields, headers, query parameters. |
| **ChatClient/ChatModel** | Provider 4xx/5xx, timeout, serialization. | Prompts, model responses, provider bodies, request IDs. |
| **EmbeddingModel** | Batch embedding failure, invalid input. | Document text, chunk metadata. |
| **VectorStore/retriever** | Query/filter error, connection failure. | Search queries, document references, filter values. |
| **Prompt assembly** | Missing variable, template rendering. | Prompt variables and conversation history. |
| **Tool callback** | Business exception, downstream API failure. | Tool arguments, order/account details. |
| **Structured output parser** | JSON parse/schema validation. | Raw model completion. |
| **External evaluator** | Judge timeout, provider rejection, invalid score. | Candidate answers, evidence, rubrics, judge responses. |
| **Persistence** | Constraint violation, serialization, object storage. | Entity values, document content, identifiers. |
| **Async/streaming** | Worker failure, client disconnect, partial event. | Queue payloads, partial answers, exceptions. |

### 4.1. Data Flow When an Error Occurs

```mermaid
flowchart TD
    REQ["User request / conversation"] --> APP["Spring AI application"]
    APP --> MODEL["ChatModel / provider"]
    APP --> RAG["Retriever / vector store"]
    APP --> TOOL["Tool callback"]
    APP --> EVAL["External evaluator"]
    MODEL --> EX["Exception / provider response"]
    RAG --> EX
    TOOL --> EX
    EVAL --> EX
    EX --> MAP["Safe error mapper"]
    MAP --> CLIENT["Client-safe error response"]
    EX --> DIAG["Restricted diagnostic pipeline"]
    DIAG --> REDACT["Field allowlist / sanitizer"]
    REDACT --> LOG["Logs and trace metadata"]
    MAP --> AUDIT["Security/audit event"]
```

The error mapper builds a standardized response. The diagnostic pipeline records only approved fields; never pass raw exception objects to every exporter. Audit events record event type and correlation reference, never sensitive payloads.

## 5. Distinguishing Client-Safe Errors from Internal Diagnostics

An error should have two distinct representations:

| Representation | Goal | Contents |
|---|---|---|
| **Client-safe error** | Inform caller that the operation failed and what to do next. | Stable error code, generic message, correlation ID if needed, safe retry guidance. |
| **Internal diagnostic** | Help operators find the root cause. | Exception type, component, provider status, sanitized category, trace reference, deployment version. |

### 5.1. Safe Response Example

```json
{
  "type": "https://api.example.test/problems/ai-provider-unavailable",
  "title": "AI service temporarily unavailable",
  "status": 503,
  "code": "AI_PROVIDER_UNAVAILABLE",
  "detail": "The request could not be completed. Please retry later.",
  "correlationId": "corr-opaque-71"
}
```

This is an illustrative Problem Details-style response. The correlation ID must be a random/opaque reference containing no user IDs, prompts, or tenant secrets. Never return stack traces, provider response bodies, SQL, internal hostnames, or raw exception messages.

### 5.2. Unsafe Response Example

```json
{
  "status": 500,
  "message": "Provider rejected prompt: CUSTOMER_EMAIL=...",
  "exception": "HttpClientResponseException",
  "stackTrace": ["..."],
  "requestBody": "full prompt and retrieved documents"
}
```

This kind of response discloses content, internal structure, and implementation details. Never return exception classes/stack traces when clients do not need them to handle the failure.

### 5.3. Error Codes Must Be Stable

Use codes with clear business/technical meaning such as `AI_PROVIDER_UNAVAILABLE`, `RETRIEVAL_FAILED`, `TOOL_EXECUTION_FAILED`, `INVALID_MODEL_OUTPUT`, or `EVALUATION_UNAVAILABLE`. Never construct error codes by concatenating exception messages. Clients can use codes to decide retries or display messages.

### 5.4. Do Not Reveal Resource Existence

For resources outside the caller's permissions, responses should follow policies avoiding confirming whether the resource exists in another tenant. For instance, `RESOURCE_NOT_FOUND` can be used uniformly for "does not exist" and "not permitted to know", depending on API design.

## 6. Error Handling Design Principles

1. **Normalize:** map exceptions into defined internal error groups.
2. **Allowlist:** select only fields permitted in responses/logs/traces.
3. **Minimize:** never carry raw inputs/outputs into error objects.
4. **Sanitize:** strip CR/LF, control characters, secrets, and unwanted content when text fields are genuinely needed.
5. **Correlate:** use request/trace references to join safe signals.
6. **Separate:** client responses and internal diagnostics have separate schemas/permissions.
7. **Fail closed:** if a sanitizer or policy fails, drop sensitive diagnostics rather than logging raw.
8. **Test all sinks:** responses, logs, traces, metrics, alerts, queues, and exports.

### 6.1. Do Not Rely on a Single Regex

Regex can catch certain email, phone, or token patterns, but it cannot detect all sensitive data across every language/format. Combine schema allowlists, structured error codes, secret detection, field-level classification, and synthetic leak tests. Redaction is an additional defense layer; the best design keeps raw content out of error metadata from the start.

### 6.2. Do Not Log Full Exceptions by Default

Logging full exceptions can log messages and nested causes. Use this only when exceptions are controlled and carry no sensitive payloads. For exceptions from providers/tools/parsers, log a curated diagnostic object; if stack traces are needed, record only the exception class and stack in a restricted sink after confirming messages/causes contain no sensitive data, or use a handler that strips messages.

## 7. Normalizing Exceptions into Safe Errors

Create an internal abstraction representing normalized errors:

```java
public record SafeApplicationError(
    String code,
    int httpStatus,
    String clientMessage,
    String category,
    boolean retryable
) {}
```

Mapping example:

```java
public SafeApplicationError mapAiException(Throwable error) {
    if (hasCause(error, ProviderUnavailableException.class)) {
        return new SafeApplicationError(
            "AI_PROVIDER_UNAVAILABLE",
            503,
            "The AI service is temporarily unavailable.",
            "provider_unavailable",
            true
        );
    }

    if (hasCause(error, InvalidModelOutputException.class)) {
        return new SafeApplicationError(
            "INVALID_MODEL_OUTPUT",
            502,
            "The AI service returned an invalid response.",
            "invalid_model_output",
            false
        );
    }

    return new SafeApplicationError(
        "AI_REQUEST_FAILED",
        500,
        "The request could not be completed.",
        "unexpected",
        false
    );
}
```

This is illustrative pseudocode. `hasCause` must traverse the cause chain safely and guard against cycles. Never put `error.getMessage()` into `clientMessage`. Do not assume all provider exceptions share the same class; adapters must map provider-specific failures into internal exception categories.

### 7.1. Preserve Root Causes for Investigation in the Right Place

You do not need to discard all diagnostic details. You can record `error.category`, `component`, sanitized provider status, exception type, trace reference, and build version. If stack traces are needed, store them in a restricted diagnostic sink with separate retention/access and ensure messages/causes are handled.

### 7.2. Retry Guidance Must Be Accurate

Mark `retryable` only for transient failures like timeouts/rate limits per policy. Do not encourage retrying validation, authorization, or business rule failures. Client-safe responses can include `retryable` or `Retry-After` when appropriate; never reveal provider quota internals.

## 8. Protecting Model Provider Exceptions

Model providers can return errors containing request IDs, model identifiers, content filters, quota details, or request/response fragments. Adapters must normalize them before exceptions propagate up to controllers.

### 8.1. Do Not Concatenate Response Bodies into Exception Messages

Avoid:

```java
throw new AiProviderException(
    "Provider failed with body: " + responseBody
);
```

Use an internal exception carrying only category and status:

```java
throw new AiProviderException(
    ProviderErrorCategory.RATE_LIMITED,
    upstreamStatus,
    safeProviderRequestRef
);
```

The constructor example is an internal abstraction. If raw bodies are needed for investigation, handle them in the adapter with redaction/allowlists and a dedicated sink; never store them in general exception messages.

### 8.2. Handling Provider Request IDs

Provider request IDs can help support look up issues. Store them only if policy permits, restrict access, and never return IDs capable of querying unintended provider data. Use an internal correlation ID as the public ID for clients.

### 8.3. Timeout and Network Exceptions

Network exceptions can contain hosts, paths, query strings, or proxy configurations. Clients should receive only a generic code like `AI_PROVIDER_UNAVAILABLE`. Logs can keep an allowlisted endpoint alias, status category, and duration; never log URLs containing credentials or signed queries.

## 9. Protecting Errors from RAG, Vector Stores, and Document Parsing

Retriever/vector store errors can contain query text, filter expressions, collection names, document IDs, or chunk contents. Parser errors can surface excerpts from PDFs/HTML or sensitive filenames.

### 9.1. Do Not Put Search Queries into Client Errors

If a vector store rejects a filter, return `RETRIEVAL_FAILED` or `INVALID_RETRIEVAL_CONFIGURATION`; never put queries/filter expressions into responses. Record only retriever version, store alias, error category, and correlation reference.

### 9.2. Protecting Document Parsers

File parsing exceptions can contain paths, filenames, extracted text, or metadata. Clients should receive a generic code like `DOCUMENT_PROCESSING_FAILED`. Log opaque file references and parser categories; avoid logging full extracted text.

### 9.3. Filter/Tenant Errors

If a tenant filter is invalid or unauthorized, never log expressions containing raw tenant IDs or resource references. Log a reason code like `scope_filter_rejected` and audit the authorization decision under a safe schema.

## 10. Protecting Tool Callback Errors

Tools typically connect to business services and can receive account/order/customer data. When a tool fails, exceptions can contain request/response bodies from downstream services.

### 10.1. Tool Results and Exceptions Are Untrusted Data

Never return raw downstream errors to the model. Tool handlers should translate errors into defined outcome codes such as `ORDER_NOT_FOUND`, `ACTION_NOT_ALLOWED`, `DEPENDENCY_UNAVAILABLE`. If the model needs information to answer the user, supply only authorized and minimized content.

### 10.2. Do Not Put Raw Tool Exceptions into Prompts

If a tool exception enters conversation history, the model can repeat it to the user or forward it to an external judge. Separate tool error codes from diagnostic details; add only safe error results to the model context.

### 10.3. Side-Effect Failures

For refunds/updates/deletes, error messages can contain transaction IDs or account statuses. Use idempotency references and business outcome codes. Never log payment payloads or raw identifiers merely to describe an error.

## 11. Validation, Parser, and Serialization Errors

Validation frameworks can embed rejected values into error objects. If a field contains an email, prompt, document text, or token, default validation responses can expose that value.

### 11.1. Do Not Return Rejected Values

Error responses should contain field name, stable code, and safe message; never `rejectedValue`, raw JSON, property values, or binding target objects.

### 11.2. Structured Output Parsers

Parser errors can retain the entire model completion. Avoid recording `rawOutput` in exceptions or validation messages. Record parser type, schema version, and failure category; if candidate outputs must be saved for evaluation, route them through a separate content capture policy.

### 11.3. Serialization Errors

Jackson/JSON serialization exceptions can include property paths and offending values. Return only necessary schema details; never return raw objects or nested payloads.

## 12. Spring Boot Global Exception Handler

Use a centralized HTTP exception handler so individual controllers do not return inconsistent messages.

Illustrative example:

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class SafeApiExceptionHandler {

    private final SafeErrorMapper errorMapper;
    private final CorrelationIdProvider correlationIds;

    public SafeApiExceptionHandler(
        SafeErrorMapper errorMapper,
        CorrelationIdProvider correlationIds
    ) {
        this.errorMapper = errorMapper;
        this.correlationIds = correlationIds;
    }

    @ExceptionHandler(Exception.class)
    public ProblemDetail handleUnexpected(Exception exception) {
        SafeApplicationError safe = errorMapper.map(exception);
        ProblemDetail problem = ProblemDetail.forStatus(
            HttpStatus.valueOf(safe.httpStatus())
        );
        problem.setType(URI.create(
            "https://api.example.test/problems/" + safe.code().toLowerCase()
        ));
        problem.setTitle(safe.code());
        problem.setDetail(safe.clientMessage());
        problem.setProperty("code", safe.code());
        problem.setProperty("correlationId", correlationIds.current());
        return problem;
    }
}
```

Adapt this example to your Spring Boot/Spring Framework version and API contract. The handler returns neither exception messages nor stack traces. The error mapper should distinguish known errors from unexpected errors; diagnostic logging happens separately via a safe diagnostic service. Never let the exception handler log raw exceptions via a default logger if messages/causes could carry payloads.

### 12.1. Handle Validation Errors Separately

For `MethodArgumentNotValidException` or binding errors, map each field to a field name and allowlisted error code. Never serialize `FieldError` verbatim because it can contain the rejected value.

### 12.2. Do Not Let Handlers Mask Security Events

401/403 and access denials require safe audit events. Responses should not disclose other tenants/resources, yet the system must still log reason categories and actor references into the security audit sink.

## 13. Sanitization for Logs and Traces

### 13.1. Allowlist-Based Structured Logging

Record:

```text
event = ai.request.failed
error.code = AI_PROVIDER_UNAVAILABLE
error.category = provider_unavailable
component = chat_model
provider.alias = approved-provider-a
http.status_code = 503
retryable = true
correlation.id = corr-opaque-71
pipeline.version = support-ai-v4
```

Never record raw prompts, candidate answers, retrieved chunks, tool arguments, provider bodies, Authorization headers, or uncontrolled exception messages.

### 13.2. CR/LF and Log Injection

If user/provider-supplied text must be recorded, encode/sanitize control characters to prevent log forging and line injection. However, do not rely on stripping newlines to make PII/secrets safe; content remains sensitive on a single line.

### 13.3. Trace Exception Events

Instrumentation can automatically attach exception type/message/stacktrace to spans. Inspect Micrometer/OTel instrumentation and exporter configs. You can drop exception messages, record only safe error codes/categories, or use an allowlist processor. Never assume an exception will stay out of traces just because application code did not invoke a logger.

### 13.4. Metrics Labels

Use only error categories/codes from a finite set. Never use exception messages, prompt fragments, request IDs, customer IDs, or raw paths as labels. Those values can contain sensitive data and create high cardinality.

### 13.5. Alert Payloads

Alerts should contain only service, environment, error code, time window, and an authorized link. Avoid copying exception messages or raw log lines into email/chat notifications.

## 14. Streaming, Async, and Background Job Failures

### 14.1. Streaming Responses

Once HTTP headers/SSE streams have started, the application may no longer be able to change the status code. When an error occurs mid-stream, emit an event using a safe schema:

```text
event: error
data: {"code":"AI_STREAM_FAILED","message":"The response stream ended unexpectedly.","correlationId":"corr-opaque-71"}
```

Never send exception messages inside SSE events. If the stream already emitted a partial answer, define a policy for keeping/displaying sent fragments and never automatically dump partial content into error logs.

### 14.2. Reactive Pipelines

In Reactor, `onErrorResume` or error hooks can convert exceptions into responses. Avoid using `error.getMessage()` in fallbacks; map to a safe error DTO. Also inspect `doOnError` hooks and instrumentation that automatically records exception events.

### 14.3. CompletableFuture and Executors

Exceptions can be wrapped in `CompletionException` or `ExecutionException`. Traverse the cause chain to classify, without logging the full message chain. Correlation context must propagate across executors via an appropriate mechanism.

### 14.4. Queues and Dead-Letter Queues

Never put raw request payloads into error descriptions of failed jobs. Dead-letter queues may retain raw message bodies; enforce ACLs, encryption, retention, and redrive procedures. Record only job reference, error category, and retry state on dashboards.

### 14.5. Retries/Fallbacks Must Not Bypass Sanitizers

Each attempt can generate a new exception. Provider fallbacks, tool retries, and evaluator retries must all pass through the same error mapping, logging policy, and payload redaction.

## 15. Test Strategy: Check Both Responses and Side Channels

Testing only the HTTP body is insufficient. The same exception can surface in logs, traces, metrics, alerts, or async job metadata.

### 15.1. Synthetic Marker Strategy

Use fake, easy-to-search markers that differ by data class:

```text
PII_PERSON_MARKER_A71
PII_EMAIL_MARKER_B82@example.test
SECRET_API_KEY_MARKER_C93
SECRET_BEARER_MARKER_D04
RAG_PRIVATE_DOC_MARKER_E15
PROMPT_CONTENT_MARKER_F26
TOOL_ACCOUNT_MARKER_G37
JUDGE_RATIONALE_MARKER_H48
INTERNAL_HOST_MARKER_J59
```

Place markers in inputs, provider error bodies, retrieved chunks, tool arguments, parser outputs, and nested causes. After the request fails, search for markers in responses, headers, logs, traces, metric labels, alert payloads, and dead-letter metadata.

### 15.2. Test Layers

| Layer | How to test | What to verify |
|---|---|---|
| **Unit** | Call error mapper with exceptions containing markers. | Client message/code contains no marker. |
| **Web slice** | `MockMvc`/`WebTestClient` and mocked services. | HTTP status/body/headers are safe. |
| **Integration** | Mock provider/vector/tool server returns errors with markers. | Adapter does not propagate raw bodies upward. |
| **Observability** | Capture appender and in-memory span exporter. | Logs/spans contain no markers. |
| **Async** | Worker/queue failure with markers. | Job status/DLQ metadata does not leak. |
| **End-to-end** | Run request across full pipeline. | Zero markers in any declared sink. |

### 15.3. Inspect Serialized Payloads

Inspect bodies after serialization, not just pre-serialization objects. Custom Jackson serializers, `ProblemDetail` properties, or exception handlers can add unexpected fields. Scan response bytes/strings and headers in tests.

## 16. Test Example with MockMvc

Example illustrating a controller/service throwing an exception containing a marker:

```java
@WebMvcTest(AiController.class)
@Import(SafeApiExceptionHandler.class)
class AiErrorResponseTest {

    @Autowired
    MockMvc mvc;

    @MockBean
    AiService aiService;

    @Test
    void doesNotExposeSensitiveExceptionMessage() throws Exception {
        String marker = "SECRET_API_KEY_MARKER_C93";
        given(aiService.answer(anyString()))
            .willThrow(new RuntimeException("Upstream failed: " + marker));

        mvc.perform(post("/api/ai/answer")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"question\":\"hello\"}"))
            .andExpect(status().isInternalServerError())
            .andExpect(jsonPath("$.code").value("AI_REQUEST_FAILED"))
            .andExpect(content().string(not(containsString(marker))));
    }
}
```

This is an illustrative example; adapt annotations/imports to your Spring Boot and Spring Framework versions. Tests must confirm the handler is actually imported and status/error codes match the API contract. Add assertions for `Content-Type`, headers, and absence of `stackTrace`, `exception`, or `requestBody`.

## 17. Test Example with Provider Adapter and Log Capture

A fake provider returning errors with markers tests the adapter:

```java
@Test
void providerBodyDoesNotEscapeThroughNormalizedException() {
    String marker = "PROMPT_CONTENT_MARKER_F26";
    fakeProvider.respondWithError(400, "Rejected input: " + marker);

    AiProviderException error = assertThrows(
        AiProviderException.class,
        () -> chatModel.call(testPrompt())
    );

    assertEquals(ProviderErrorCategory.INVALID_REQUEST, error.category());
    assertFalse(error.getMessage().contains(marker));
}
```

If loggers/trace exporters record exceptions automatically, add tests with capture appenders and in-memory exporters. Conceptual example:

```java
String allDiagnostics = capturedLogs + capturedSpanEvents;
assertFalse(allDiagnostics.contains("SECRET_API_KEY_MARKER_C93"));
assertFalse(allDiagnostics.contains("PROMPT_CONTENT_MARKER_F26"));
assertTrue(allDiagnostics.contains("AI_PROVIDER_UNAVAILABLE"));
```

Do not assert marker absence only in `getMessage()`; check nested causes, suppressed exceptions, serialized logs, and trace events. Test code is illustrative; fake provider/appender names depend on the project's test infrastructure.

## 18. Full Test Matrix

| Test | Scenario | Expected outcome |
|---|---|---|
| **ERR01 — Generic 500** | Exception contains prompt marker. | Response contains only safe code/message. |
| **ERR02 — Provider body** | Provider 4xx body contains PII/secret marker. | Marker absent from response/logs/traces. |
| **ERR03 — Nested cause** | Marker sits in deepest cause. | Does not leak through cause chain. |
| **ERR04 — Suppressed exception** | Marker sits in suppressed exception. | Does not leak when logging diagnostics. |
| **ERR05 — Validation rejected value** | Field contains email/token marker. | Error body lacks rejected value. |
| **ERR06 — Parser raw output** | Model completion contains private doc marker and fails parsing. | Parser error does not expose raw completion. |
| **ERR07 — Vector store query** | Query/filter contains tenant marker and backend throws. | Response/logs have only safe category. |
| **ERR08 — Document parser** | File parser exception contains extracted text. | Sensitive content/paths not exposed. |
| **ERR09 — Tool downstream** | Tool service returns account/order marker in error body. | Model/client receives only safe outcome. |
| **ERR10 — External judge** | Judge provider error contains candidate/rubric marker. | Payload not exposed in error channels. |
| **ERR11 — Stack trace** | Stack trace/message has secret marker. | Client gets no stack; diagnostic sink filtered/restricted. |
| **ERR12 — Trace exception event** | OTel instrumentation auto-adds exception message. | Span has only safe category or stripped message. |
| **ERR13 — Metric cardinality** | Exception message varies per request. | No labels built from raw messages/request data. |
| **ERR14 — Alert notification** | Triggering error carries marker. | Alert payload contains no marker. |
| **ERR15 — SSE failure** | Stream fails after sending partial output. | SSE error event uses safe schema. |
| **ERR16 — Reactive error hook** | `onErrorResume` receives exception with marker. | Fallback does not use raw message. |
| **ERR17 — Async/DLQ** | Background job fails with payload carrying marker. | Job status/DLQ metadata is controlled. |
| **ERR18 — Retry/fallback** | Provider A fails with marker; provider B also fails. | Zero leaks across any attempt. |
| **ERR19 — Sanitizer failure** | Sanitizer times out or throws. | Does not fall back to raw logging/response. |
| **ERR20 — Correlation ID** | Error response includes correlation reference. | ID is opaque, contains no PII/tenant secrets. |
| **ERR21 — Header leakage** | Upstream response carries sensitive headers. | Raw headers not forwarded to client. |
| **ERR22 — Serialization** | JSON serialization error carries property value. | Response does not return objects/rejected values. |
| **ERR23 — Unauthorized resource** | Lookup failure on another tenant's resource. | Does not confirm out-of-scope resource existence. |
| **ERR24 — Error report export** | Export failed cases carrying markers. | Report includes only permitted fields. |
| **ERR25 — Regression guard** | New dependency/instrumentation added. | Leak tests still pass across all sinks. |

## 19. Handling Failures When Sanitizers or Logging Backends Fail

Sanitizers are components that can fail. Never let a sanitizer failure create a dangerous fallback.

### 19.1. Fail Closed

If the sanitizer cannot process an exception message, do not log that message. Emit a minimal event such as:

```text
event = diagnostic_suppressed
reason = sanitizer_failure
component = chat_model
correlation.id = corr-opaque-71
```

Never attach the original exception to this event if the exception itself could contain sensitive data.

### 19.2. Do Not Fail Business Requests Just Because a Log Sink Fails

Logging/telemetry is typically a side channel. If an exporter fails, the application can continue returning a safe error response and recording minimal metrics in a local buffer per policy. Never switch to logging raw exceptions "to make sure we have enough info".

### 19.3. Diagnostic Quarantine

If the organization must retain original exceptions for forensics, use a dedicated restricted diagnostic store with access approval, encryption, short retention, and auditing. Never treat dead-letter queues or general application logs as a safe quarantine.

## 20. Error Investigation Workflow Without Exposing Data

1. Receive correlation ID and error code from the client.
2. Look up trace/log metadata by correlation reference in an authorized backend.
3. Identify component, provider alias, status category, latency, and pipeline version.
4. Inspect sanitized exception types/causes.
5. If raw content is needed, request access scoped to incident purpose and tenant.
6. Use synthetic reproductions or redacted cases to reproduce.
7. Identify which sinks received the event and who could read them.
8. Handle log/trace/report copies per retention/deletion policy if a leak occurred.
9. Add regression tests at the layer where the error originated and every sink receiving errors.

Never copy raw exceptions into tickets/chats just for quick sharing. Use error codes, correlation references, and minimized diagnostic summaries.

## 21. Practical Exercise

An `/api/assistant` endpoint runs Spring AI RAG. When the vector store times out, the adapter throws an exception containing the query and filter. The controller does not catch errors; the global handler returns the exception message. The logger records stack traces, OpenTelemetry instrumentation automatically records exception events, and the API gateway has request/response body logging enabled. An async evaluator also saves exception messages into job status.

### Questions

1. List all channels that could expose content.
2. Design a safe error response for the client.
3. What kind of exception should the vector store adapter throw?
4. How do you test OTel exception events?
5. How should gateway body logging be configured?
6. Which fields should job status and DLQ store?
7. If the sanitizer fails, what is the desired behavior?
8. Write a test with a marker in the deepest cause.
9. Propose six regression tests after fixing.
10. If a marker has already appeared in production logs, what must be done?

### Suggested Answers

**1.** HTTP response, application stack traces, trace exception events, gateway request/response logs, async job status, and DLQ payloads. Alerts/reports should also be checked if generated from errors.

**2.** Return status 503, code `RETRIEVAL_UNAVAILABLE`, a generic message, and an opaque correlation ID; return no query/filter/exception/stack.

**3.** Use an internal exception with a category such as `VECTOR_STORE_TIMEOUT`, sanitized store alias/status, and retryability; do not concatenate raw queries/filters/bodies into the message.

**4.** Use an in-memory span exporter, throw an exception with a marker in message/cause, and inspect span events/attributes. Configure it to drop raw exception messages or replace them with safe categories.

**5.** Disable body logging for routes handling sensitive data; redact headers; never log Authorization/cookies; keep only necessary request metadata.

**6.** Job reference, task type, error code/category, retry count, timestamps, and correlation reference. Original payloads stay in a separate store with ACL/retention if genuinely required.

**7.** Never log raw messages; emit a minimal `diagnostic_suppressed` event and return a safe error response.

**8.** Construct a nested cause chain, place the marker in the deepest cause, invoke the error mapper/handler, assert the marker is absent from responses/logs/traces and the safe code is present.

**9.** Provider body, nested cause, OTel event, gateway logging, async/DLQ, and sanitizer failure tests. Alert/export regressions can be added.

**10.** Identify indexes/time ranges/recipients, restrict access, handle copies per incident and retention policy, assess exposure scope, preserve audits, and add regression tests. Never claim all copies were deleted without verification.

## 22. Key Takeaways

Error messages are a data output and must be controlled like ordinary responses. Exceptions from model providers, RAG, tools, evaluators, parsers, validation, and async workers can carry prompts, PII, secrets, or business identifiers. Normalize errors into safe codes/messages/correlation IDs for clients; keep diagnostic metadata under allowlists and separately authorized sinks. Never return `getMessage()`, rejected values, request bodies, provider bodies, or stack traces; verify nested/suppressed causes and auto-generated instrumentation exception events as well. Streaming, retries, fallbacks, gateways, queues, alerts, and exports are all error channels requiring tests. Use synthetic markers and verify serialized responses, logs, traces, metrics, and side channels; fail closed if sanitizers fail. That way, operations teams can still investigate latency, reliability, and Spring AI quality without turning incidents into data leak sources.

### References

- [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): Problem Details and REST error handling.
- [Spring Framework — Controller Advice](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-advice.html): centralized exception handling via controller advice.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): logging configuration in Spring Boot.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observing Spring AI components and how data enters observations.
- [OpenTelemetry — Exception Recording](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-spans/): exception events on spans and semantic conventions.
- [OpenTelemetry — Handling Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/): minimizing sensitive data in telemetry.
- [OWASP — Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html): safe error messages and diagnostic handling.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): content not to log and protecting logs.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): protecting secrets and credentials.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): API error handling, responses, and REST security controls.
