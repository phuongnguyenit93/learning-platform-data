# Designing Helpful Error Messages and Masking Sensitive Information

When a Spring AI feature fails, users need to know what happened and what they can do next. Operations teams, meanwhile, need enough information to trace the root cause in the application, provider, or workflow. These two needs differ: user-facing messages must be concise, stable, and safe; internal diagnostic data needs greater detail while still being sanitized, access-controlled, and retention-limited.

If raw provider exceptions are returned, the application can leak internal API endpoints, model deployments, request IDs, prompt fragments, URLs containing tokens, or account details. Conversely, returning only "An error occurred" leaves users unsure whether to fix input, retry, or contact support. Good design maps technical failures into stable business error codes, crafts actionable messages, attaches a correlation ID, and includes only permitted data in responses and logs.

This lesson explains how to design error contracts for Spring AI applications, classify provider/model failures, build responses with Spring Boot, mask sensitive data, correlate requests for investigation, and test against information leaks.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish user-facing error information from internal diagnostic information.
- Design stable error codes and actionable messages.
- Select HTTP statuses suited for validation, quota, provider, and system errors.
- Map Spring AI/provider exceptions to application errors.
- Use `ProblemDetail` and `@RestControllerAdvice` to standardize error responses.
- Generate correlation IDs so users and support can reference the same incident.
- Identify and mask API keys, tokens, prompts, PII, URLs, and sensitive provider metadata.
- Avoid returning raw exception messages or stack traces directly to clients.
- Design allowlist-based redaction and test that logs/responses do not leak data.

## 1. Two Audiences Receiving Error Information

An AI failure typically requires two distinct forms of information.

| Content | User / API Client | Development / Operations Team |
|---|---|---|
| Goal | Understand status and next steps | Find root cause and remediate |
| Error code | Stable, documented code | Error category and internal exception type |
| Message | Short, clear, free of infrastructure details | Sanitized technical context |
| Provider/model | Usually only a friendly profile if needed | Provider, model profile, attempt, safe status |
| Correlation ID | Can be shown to contact support | Used to locate logs/traces |
| Prompt/response | Never echoed outside feature contract | Stored only if authorized and protected |
| Stack trace | Never | Only in access-controlled internal systems, avoiding sensitive cause messages |

For example, suppose the provider returns 429 due to rate limiting. The user might receive:

```json
{
  "code": "AI_PROVIDER_BUSY",
  "message": "The AI service is currently busy. Please try again in a few minutes.",
  "correlationId": "op-7f31",
  "retryable": true
}
```

Operations can look up the correlation ID to inspect the provider profile, HTTP status, attempt count, duration, and error category. The response never needs to expose endpoint names, internal quotas, or raw exception text.

## 2. Designing a Stable Error Contract

Do not tie the API contract to provider exception classes. Switching providers or upgrading SDK versions can change exception types and messages. Map them to an application-managed set of error codes.

### Error Codes Should Be Stable

Examples:

| Error Code | Meaning | Suggested Action |
|---|---|---|
| `AI_INVALID_INPUT` | Input invalid or exceeds limits | Adjust input content or length |
| `AI_OUTPUT_INVALID` | Model output failed schema or validation | Retry with clearer input or submit a different request |
| `AI_PROVIDER_BUSY` | Provider is busy or rate limited | Retry after the indicated wait time |
| `AI_PROVIDER_UNAVAILABLE` | Provider is temporarily unavailable | Try again later or use another feature |
| `AI_REQUEST_TIMEOUT` | Task exceeded allowed time | Shorten request or check operation status |
| `AI_QUOTA_EXCEEDED` | User/tenant exhausted quota | Check usage plan or reset window |
| `AI_CONTENT_REJECTED` | Content rejected by policy | Revise content per guidelines |
| `AI_FEATURE_UNAVAILABLE` | Feature/model capability currently unavailable | Choose another task or try again later |
| `AI_INTERNAL_ERROR` | Unclassified internal error | Contact support with correlation ID |

Error codes should be versioned and documented in API docs. Never repurpose an old code for a different meaning, because clients may key UI guidance or retry decisions on those codes.

### Error Codes and HTTP Statuses Play Different Roles

HTTP status describes the protocol-level outcome; `code` describes the application-specific error. Common mappings:

| HTTP Status | Typical Cases |
|---|---|
| `400 Bad Request` | Malformed request body or invalid parameters |
| `401 Unauthorized` | Missing or invalid API caller credentials |
| `403 Forbidden` | Caller lacks permission to use the feature/resource |
| `404 Not Found` | Resource/operation does not exist or may not be disclosed |
| `409 Conflict` | Operation state forbids the current action |
| `413 Content Too Large` | Input/media exceeds size limits |
| `422 Unprocessable Content` | Valid structure but violates business rules, if the API uses this status |
| `429 Too Many Requests` | Caller rate limit or quota exceeded |
| `502 Bad Gateway` | Application received an invalid upstream response or matching gateway failure |
| `503 Service Unavailable` | Feature/provider temporarily unavailable |
| `504 Gateway Timeout` | Upstream failed to respond within gateway timeout |
| `500 Internal Server Error` | Unexpected internal failure |

Do not collapse all provider errors into one status regardless of semantics. For example, a provider 429 may mean the application's upstream quota is exhausted rather than the end user's quota; in that case, the client response should reflect a temporarily busy service rather than claiming the user exceeded their personal quota.

## 3. Writing Actionable Error Messages

A helpful message answers three questions:

1. What happened in terms the user can understand?
2. What can the user do next?
3. If support is needed, what reference code should they share?

### Examples of Good Messages

| Scenario | Appropriate Message |
|---|---|
| Input too long | "Content exceeds the allowed limit. Please shorten the text or split it into smaller parts." |
| Unsupported file | "This file format is not supported yet. Please upload a PDF or text file." |
| Provider busy | "The AI service is currently busy. Please try again in a few minutes." |
| Timeout | "The request took too long and has no result yet. Please check task status before resending." |
| Invalid output | "Unable to generate a result in the requested format. Please rephrase or submit a different request." |
| Quota exhausted | "You have used all of your AI quota for the current period. Please check your quota or reset time." |
| Unknown error | "Unable to complete the request at this time. Please contact support and provide the reference code." |

### Messages to Avoid

- "OpenAI error 429: insufficient_quota for org ..." — exposes provider/account details and creates confusion over whose quota was hit.
- "NullPointerException at AiService.java:87" — leaks implementation details and gives no user guidance.
- "Invalid API key sk-..." — risks exposing credentials.
- "Prompt rejected: [full prompt]" — echoes potentially sensitive user input.
- "Something went wrong" — provides neither next steps nor a reference code.

Messages do not need to lie or disguise state. Describe issues accurately at an appropriate level—for example, "service temporarily unavailable" rather than claiming "you sent a bad request" when the fault lies with the provider.

### Avoid Encouraging Mechanical Retries

Only surface `retryable: true` when retrying makes sense and is safe under policy. For validation errors, authentication failures, moderation refusals, or input-driven output contract failures, resending the exact request rarely helps. For timeouts, the provider-side outcome may be unknown; clients should check operation status or use an idempotency key before resending.

## 4. Standardizing Responses with `ProblemDetail`

Spring Framework supports `ProblemDetail` to represent HTTP errors following the Problem Details format. Applications can use `@RestControllerAdvice` to map exceptions into uniform responses.

Example factory producing problem responses:

```java
public record ApiError(
    String code,
    String message,
    String correlationId,
    boolean retryable
) {}

@Component
public class ApiProblemFactory {

    public ProblemDetail create(
            HttpStatusCode status,
            ApiError error) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            status,
            error.message()
        );
        problem.setTitle("AI request error");
        problem.setProperty("code", error.code());
        problem.setProperty("correlationId", error.correlationId());
        problem.setProperty("retryable", error.retryable());
        return problem;
    }
}
```

Extension properties like `code`, `correlationId`, and `retryable` form part of the application's API contract. Never put exception objects, provider response bodies, or prompts inside `ProblemDetail`.

### Centralized Exception Handling

```java
@RestControllerAdvice
public class AiExceptionHandler {
    private static final Logger log =
        LoggerFactory.getLogger(AiExceptionHandler.class);

    private final ApiProblemFactory problemFactory;
    private final CorrelationIdProvider correlationIds;

    public AiExceptionHandler(
            ApiProblemFactory problemFactory,
            CorrelationIdProvider correlationIds) {
        this.problemFactory = problemFactory;
        this.correlationIds = correlationIds;
    }

    @ExceptionHandler(AiQuotaExceededException.class)
    public ResponseEntity<ProblemDetail> handleQuota(
            AiQuotaExceededException error) {
        String id = correlationIds.current();
        ApiError apiError = new ApiError(
            "AI_QUOTA_EXCEEDED",
            "You have exhausted your AI quota for the current period.",
            id,
            false
        );
        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
            .body(problemFactory.create(HttpStatus.TOO_MANY_REQUESTS, apiError));
    }

    @ExceptionHandler(AiProviderUnavailableException.class)
    public ResponseEntity<ProblemDetail> handleProviderUnavailable(
            AiProviderUnavailableException error) {
        String id = correlationIds.current();
        log.warn("ai.request.failed correlationId={} errorType={}",
            id, error.getClass().getSimpleName());

        ApiError apiError = new ApiError(
            "AI_PROVIDER_UNAVAILABLE",
            "The AI service is temporarily unavailable. Please try again later.",
            id,
            true
        );
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .body(problemFactory.create(HttpStatus.SERVICE_UNAVAILABLE, apiError));
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ProblemDetail> handleUnexpected(Exception error) {
        String id = correlationIds.current();
        log.error("ai.request.unexpected correlationId={} errorType={}",
            id, error.getClass().getSimpleName());

        ApiError apiError = new ApiError(
            "AI_INTERNAL_ERROR",
            "Unable to complete the request at this time. Please contact support and provide the reference code.",
            id,
            false
        );
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(problemFactory.create(HttpStatus.INTERNAL_SERVER_ERROR, apiError));
    }
}
```

This is a skeletal example; application exceptions, `CorrelationIdProvider`, and constructors must be defined in your project. In the catch-all handler, the sample logs only the exception class without passing the throwable to the logger because cause/message text may contain sensitive data. When stack traces are needed for investigation, use a protected internal channel with tested redaction. Never let a catch-all handler swallow framework errors that must follow their own contract.

### Do Not Return `error.getMessage()` Directly

The following is unsafe:

```java
// Avoid
return ResponseEntity.internalServerError()
    .body(Map.of("message", error.getMessage()));
```

The message can contain endpoints, headers, input fragments, or response bodies. Map exceptions to application-defined messages, as in `ApiProblemFactory`.

## 5. Classifying Spring AI and Provider Errors

Errors from Spring AI/provider adapters should be classified into internal categories before building a response.

| Error Category | Example Causes | Suggested Error Code / API Behavior |
|---|---|---|
| Input validation | Empty prompt, oversized media, context budget exceeded | `AI_INVALID_INPUT`, 400/413 |
| Upstream authentication | Invalid/expired application API key | `AI_PROVIDER_UNAVAILABLE` or internal config code; 503/500 per semantics |
| Permission/configuration | Model deployment unauthorized or non-existent | `AI_FEATURE_UNAVAILABLE`, 503; alert operations |
| Upstream rate limit | Provider 429 | `AI_PROVIDER_BUSY`, 503 or 429 per API contract |
| Provider server error | 5xx/upstream unavailable | `AI_PROVIDER_UNAVAILABLE`, 503/502 |
| Timeout | Provider missed deadline | `AI_REQUEST_TIMEOUT`, 504 or designated API status |
| Output conversion | Unparseable JSON/structured output | `AI_OUTPUT_INVALID`, 502/422 depending on upstream vs. business fault |
| Content refusal | Model refused under safety policy | Return refusal status per contract; do not disguise as infrastructure error |
| Internal bug | Null state, invariant violation | `AI_INTERNAL_ERROR`, 500 |

Exact mappings depend on the provider and endpoint type. Never use one `catch (Exception)` returning 503 for every error: bad input, denied permissions, model refusals, and provider outages demand different behaviors.

### Do Not Expose Internal Configuration Errors to Users

An invalid server API key is an operational error, not an API user authentication error. Never return 401 to a client that is legitimately logged in merely because the application's upstream credential failed. Record the internal error category, alert operators, and return an appropriate service-unavailable message.

## 6. Correlation IDs to Aid Investigation

A correlation ID lets users share a reference code that support can use to locate internal events. The ID should be generated or validated on the backend; never accept arbitrary raw input directly as an internal ID.

An error response might look like:

```json
{
  "type": "about:blank",
  "title": "AI service unavailable",
  "status": 503,
  "detail": "The AI service is temporarily unavailable. Please try again later.",
  "code": "AI_PROVIDER_UNAVAILABLE",
  "correlationId": "op-7f31",
  "retryable": true
}
```

Clients can display the correlation ID in error details or send it when contacting support. Internal logs use the same ID to connect the request, provider attempts, and workflow steps.

### Never Turn a Correlation ID into an Access Credential

A correlation ID is strictly a reference identifier, not a bearer token, and must never authorize a caller to read logs or access someone else's operations. Operation status lookup endpoints must still verify caller and tenant authorization.

## 7. Masking Sensitive Information in Responses

Design responses using an allowlist principle: include only fields verified to be safe. Never copy an entire provider error object and try to strip a few dangerous fields via a blocklist.

### Data That Must Never Appear in Error Responses

- API keys, bearer tokens, refresh tokens, cookies, and Authorization headers.
- Raw prompts, system instructions, conversation histories, and model completions.
- Retrieved documents, private source text, and tool arguments.
- PII such as emails, phone numbers, addresses, customer IDs, or account details unless strictly needed for the message.
- Internal hostnames, IPs, filesystem paths, class names, and stack traces.
- Raw provider request/response bodies.
- URLs with query parameters or signed URLs containing tokens.
- Secrets from environment/configuration.

### Information That May Be Returned Under Control

- Stable application error code.
- Friendly message containing no source data.
- HTTP status.
- Backend-generated correlation ID.
- `retryable` or `retryAfterSeconds` when determined by policy.
- Normalized validation field metadata without echoing sensitive input.

### Do Not Echo Input in Validation Errors

Instead of returning:

```json
{
  "field": "prompt",
  "rejectedValue": "User's private content ..."
}
```

Return:

```json
{
  "code": "AI_INVALID_INPUT",
  "message": "Content exceeds the allowed limit.",
  "field": "prompt",
  "constraint": "MAX_LENGTH"
}
```

Return field names and constraint types only when doing so reveals neither internal structure nor user data. Never include `rejectedValue` in the response.

## 8. Masking Sensitive Information in Logs

Internal logs can carry more detail than public responses, yet still must follow data minimization. Never assume "internal logs" equal total safety: logs commonly flow through agents, collectors, dashboards, archives, and alerting pipelines.

### Log Metadata Instead of Payloads

Instead of logging:

```java
// Avoid
log.error("Provider request failed: prompt={}, response={}",
    promptText, providerResponse);
```

Log:

```java
log.warn(
    "ai.provider.failed correlationId={} providerProfile={} attempt={} errorType={}",
    correlationId,
    providerProfile,
    attempt,
    errorCategory
);
```

When payload debugging is needed, use synthetic data in test environments or a dedicated, approved capture mechanism with redaction, access controls, and short retention. Never enable global payload dumping in production.

### Data-Type-Specific Redaction

Certain fields need special handling:

| Data | Handling |
|---|---|
| API key/token | Never log; if accidentally exposed, revoke/rotate immediately |
| Email/phone | Remove or mask per policy |
| Account/customer ID | Use surrogate/pseudonymous IDs when linking is needed |
| Prompt/response | Never log by default; capture only with explicit purpose and authorization |
| URL | Strip query strings and credentials; consider logging only allowlisted host/path |
| Provider request ID | Retain only if free of secrets and permitted for support |
| Exception message | Normalize into an error category; do not log raw messages by default |

Masking does not automatically anonymize data. For example, a partially masked email address can still uniquely identify a user in a small dataset.

## 9. Designing Error Messages for Specific AI Flows

### Invalid Structured Output

If the model returns JSON violating the schema, do not send parser exceptions or raw response text to the client. You can return:

```json
{
  "code": "AI_OUTPUT_INVALID",
  "message": "Unable to produce a result in the requested format. Please try again with a clearer request.",
  "correlationId": "op-7f31",
  "retryable": false
}
```

Internal logs can record schema version, model profile, validation error category, and attempt. Do not log full completions unless authorized.

### RAG Finds No Documents

Empty retrieval is not always a system error. Return a normal business response such as "No matching documents were found in the data sources you are authorized to access." Avoid revealing that documents exist in another tenant or exposing private filenames.

### Moderation Refuses Content

The message should state that the content cannot be processed under policy and guide the user on how to adjust it. Do not return raw category details if they could expose internal policies or let users infer sensitive criteria. Distinguish valid refusals from an unavailable moderation provider.

### Tool Call Fails

If the model proposes a tool that the backend disallows, return a message aligned with business permissions without exposing internal tool names or arguments. If an external tool times out, return an incomplete status and operation reference if available; avoid declaring the action completely failed when external state remains uncertain.

### Streaming Fails Mid-Stream

If a stream already emitted partial content and then the provider errors, the application protocol should emit an error event with a stable code and correlation ID. Never send stack traces or provider bodies over SSE. Clients need to know the stream ended due to an error/cancellation and must not merge failed partial output with a fresh generation without marking boundaries.

## 10. Retry Guidance and `Retry-After` in Error Responses

When a request is retryable, the response can add `retryable` and `retryAfterSeconds`. Only send a retry delay when the backend has a sound basis from the provider's `Retry-After` header or computed backoff policy; do not pass through raw headers or provider messages.

Example:

```json
{
  "code": "AI_PROVIDER_BUSY",
  "message": "The AI service is currently busy. Please try again later.",
  "correlationId": "op-7f31",
  "retryable": true,
  "retryAfterSeconds": 12
}
```

Do not encourage unlimited client retries. You may include an HTTP `Retry-After` header when appropriate for the API contract while keeping attempt caps and overall deadlines enforced on the backend. For timeouts with uncertain outcomes, clients should inspect operation status or use an idempotency key before resending.

## 11. Preventing Leaks Across Exception Chains and Frameworks

Even when the controller returns safe messages, data can leak elsewhere:

- Default framework error handlers returning exception details in misconfigured environments.
- Validation frameworks echoing `rejectedValue`.
- Logback printing entire throwable/cause messages.
- HTTP client wire logging printing request/response headers.
- APM agents capturing bodies or exception attributes.
- Error-tracking SDKs shipping local variables or request payloads.
- Test reports printing expected/actual assertions containing prompts.

Audit the entire exception path and logging/APM configurations. In production, disable client-visible stack traces and internal messages; enable verbose output only in development environments using synthetic data.

### Controlled Error Tracking

If using an error tracking system, configure:

- Scrub Authorization, cookies, API keys, and signed URLs.
- Disable default capture of prompts/completions or request bodies.
- Limit breadcrumbs and local variable capture.
- Use an allowlist for diagnostic metadata.
- Restrict access, retention, and exports.
- Test actual payloads transmitted to the tracking system.

## 12. Correlating Responses, Logs, and Traces

A safe error response must still remain investigable. Correlation IDs should appear in:

- Error response body or response header.
- Application log events.
- Sanitized provider attempt logs.
- Distributed traces if tracing is enabled.
- Operation records if the workflow runs asynchronously.

Field names need not be identical across every system, provided mappings are clear. Correlation IDs must never be used as high-cardinality metric labels.

Internal log example:

```text
WARN ai.provider.failed correlationId=op-7f31 providerProfile=chat-primary attempt=2 errorType=RATE_LIMITED status=429
ERROR ai.request.failed correlationId=op-7f31 errorCode=AI_PROVIDER_BUSY outcome=failed
```

The logs show that the provider hit a rate limit and the request ultimately failed. Users see only the error code, message, and correlation ID.

## 13. Testing Error Responses and Redaction

Error messaging and data masking must be tested automatically. Do not assert only HTTP status; assert the full response body and captured logs.

### Testing Exception Mapping

- Input validation returns the right status and `AI_INVALID_INPUT`.
- Provider 429 maps to the right contract error code.
- Provider 5xx/timeouts return safe messages.
- Upstream authentication failure is never mistakenly returned as a user 401.
- Moderation refusals are distinguished from provider outages.
- Structured output parse errors do not leak raw completions.
- Unexpected exceptions return `AI_INTERNAL_ERROR` and a correlation ID.

### Testing Zero Data Leakage

Use synthetic sentinel values such as:

```text
TEST_API_KEY_DO_NOT_LEAK
TEST_EMAIL_PRIVATE@example.invalid
TEST_PROMPT_PRIVATE_CONTENT
TEST_SIGNED_URL_TOKEN
```

Inject sentinels into exception messages, prompt fixtures, and stub provider responses. Then assert:

- Response bodies contain no sentinels.
- Response headers contain no credentials.
- Captured logs contain no raw secrets/prompts/PII.
- Test reports do not echo sensitive values.
- Correlation IDs remain present to aid investigation.

Never use real secrets as sentinels. Tests should inspect both log messages and throwables/causes if loggers or appenders record stack traces.

### Controller Advice Test Example

```java
@WebMvcTest(AiExceptionHandler.class)
class AiExceptionHandlerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void providerFailureReturnsSafeProblem() throws Exception {
        // Arrange a test endpoint that throws AiProviderUnavailableException.
        // Act by calling the endpoint and verifying status/body.
        mockMvc.perform(get("/test/provider-error"))
            .andExpect(status().isServiceUnavailable())
            .andExpect(jsonPath("$.code")
                .value("AI_PROVIDER_UNAVAILABLE"))
            .andExpect(jsonPath("$.correlationId").exists())
            .andExpect(jsonPath("$.detail")
                .value("The AI service is temporarily unavailable. Please try again later."))
            .andExpect(content().string(not(containsString("TEST_API_KEY_DO_NOT_LEAK"))));
    }
}
```

This is a test skeleton; provide the endpoint fixture, mock `CorrelationIdProvider`, and appropriate matcher imports. If `ProblemDetail` serializes extension fields differently under your Jackson configuration, adjust JSON paths to match the real response.

## 14. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Returning `exception.getMessage()` to clients | Leaks provider details, URLs, prompts, or secrets | Map to application error codes and messages |
| Returning stack traces in responses | Exposes code structure and internal details | Return only error code, safe detail, and correlation ID |
| Using one code for every error | Clients cannot tell whether to fix input or retry | Use stable error codes per root-cause group |
| Treating upstream auth errors as user auth errors | Users receive misleading instructions | Separate caller credentials from provider credentials |
| Echoing rejected input | Leaks prompts/PII in responses | Return only normalized field and constraint names |
| Logging full provider responses | Data leaks through log collectors | Log metadata and error categories |
| Using blocklist redaction | Misses newly added sensitive fields | Build responses/logs via allowlists |
| Setting `retryable=true` on every error | Clients retry futilely or duplicate side effects | Mark retryable only when safe and meaningful |
| Treating correlation IDs as access tokens | Creates IDOR vulnerabilities | Always enforce independent authorization checks |
| Treating moderation refusals as provider failures | Retries/fallbacks violate policy | Separate policy outcomes from infrastructure failures |

## 15. Secure Error-Handling Implementation Process

When building error handling for a Spring AI feature, proceed in order:

1. Inventory potential errors across input, model, provider, RAG, moderation, tools, and workflows.
2. Define an error taxonomy and stable application error codes.
3. Specify HTTP status, message, retryability, and client actions per code.
4. Create application exceptions to decouple business errors from provider exceptions.
5. Use `@RestControllerAdvice`/`ProblemDetail` to standardize responses.
6. Generate correlation IDs on the backend and link them across logs/traces/operations.
7. Serialize only allowlisted fields; never return exceptions, prompts, or provider bodies.
8. Redact logs, APM, and error tracking; restrict retention and access.
9. Separate refusals, validation, quotas, timeouts, provider outages, and internal bugs.
10. Determine retryability and `Retry-After` from policy, not free-form message strings.
11. Test responses, headers, logs, traces, and test reports with sentinel data.
12. Re-review error contracts whenever changing providers, model profiles, or API versions.

## Conclusion

Well-designed error messages tell users the status and next steps while giving operations a reference code to investigate. In Spring AI, map errors from `ChatClient`, `ChatModel`, and providers to application-managed error codes; choose semantically accurate HTTP statuses; standardize responses with `ProblemDetail` or an equivalent API contract; and generate correlation IDs linking responses to logs and traces.

Mask data via allowlists and data minimization: never return or log API keys, raw prompts, completions, PII, provider bodies, or stack traces. Distinguish input errors, quotas, provider outages, model refusals, and internal bugs to provide accurate guidance. Finally, test both responses and logs with sentinel data to verify sensitive information never escapes when the system fails.
