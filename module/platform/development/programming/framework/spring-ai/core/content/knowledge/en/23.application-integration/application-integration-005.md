# Input Validation and Mapping Errors to Business Responses

A Spring AI application receives data from users, constructs prompts, calls a model or provider, and turns the result into an API response. At any step, malformed data, insufficient permissions, resource limits, provider errors, or outputs violating business rules can occur. If you simply catch every exception and return the same generic message, clients cannot tell whether to fix the request, log in again, retry later, or contact support.

A well-designed application validates data at the proper boundaries, stops invalid requests before calling the model, and translates internal errors into stable responses. Those responses need appropriate HTTP statuses, business error codes, safe messages, and tracing information. When the model returns a result, the application must also validate its structure and domain rules before persisting it or taking action.

This lesson shows how to build multi-layer validation for a Spring AI application, classify errors from the request down to the provider, map errors to HTTP responses according to an API contract, and test both success and failure branches.

After this lesson, you will be able to:

- Identify what data must be validated at the controller, service, provider boundary, and post-output stage.
- Use Jakarta Bean Validation to validate request DTOs.
- Validate access permissions, payload size, file format, and usage limits before calling the model.
- Distinguish input errors, business errors, configuration errors, provider errors, timeouts, and invalid outputs.
- Standardize errors with `ProblemDetail` and stable error codes.
- Map errors to HTTP statuses without leaking internal information.
- Distinguish retryable errors from errors requiring the user to fix the request.
- Validate model output before returning it or performing side effects.
- Write tests verifying that invalid requests do not invoke the provider.

## 1. Processing Flow and Validation Boundaries

An AI request passes through multiple layers:

1. HTTP receives JSON, multipart data, or URL parameters.
2. The controller checks syntax, required fields, and input bounds.
3. The service checks permissions, business state, and quotas.
4. The application constructs prompts/options and calls `ChatClient` or `ChatModel`.
5. The provider processes the request and returns a result or an error.
6. The application parses, validates, and converts the output into a business response.
7. The controller returns the HTTP response to the client.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Parse and validate DTO"]
    B --> C{"Request valid?"}
    C -->|No| E["400 / 413 / 415"]
    C -->|Yes| D["Check permissions and business rules"]
    D --> F{"Allowed?"}
    F -->|No| G["403 / 404 / 409 / 429"]
    F -->|Yes| H["Build Prompt and call Spring AI"]
    H --> I{"Provider succeeded?"}
    I -->|No| J["Classify upstream error"]
    J --> K["502 / 503 / 504 or business code"]
    I -->|Yes| L["Parse and validate output"]
    L --> M{"Output valid?"}
    M -->|No| N["Output / policy error"]
    M -->|Yes| O["Build business response"]
    O --> P["HTTP response"]
~~~

Each layer has distinct responsibilities:

| Layer | Primary Checks | Example Failures |
|---|---|---|
| HTTP/controller | Request syntax and shape | Malformed JSON, missing fields, oversized file |
| Application/service | Permissions and business conditions | Conversation does not belong to user, quota exceeded |
| Provider boundary | Configuration, capabilities, and external service errors | Invalid server API key, rate limit, timeout |
| Output boundary | Structure and semantics of model result | Unparseable JSON, missing fields, out-of-range values |
| Persistence/action | Preconditions before saving or performing side effects | State changed, conflicting data |

Validate as early as possible at the layer with enough context to decide. For instance, malformed JSON must be rejected before entering the service; conversation access permissions must be enforced on the backend; AI outputs must be verified after receiving the model response.

## 2. Validating Request DTOs with Jakarta Bean Validation

Spring Boot integrates Jakarta Bean Validation via the `spring-boot-starter-validation` dependency. DTOs use annotations to declare basic constraints.

Example:

~~~java
public record AskRequest(
    @NotBlank(message = "question is required")
    @Size(max = 4000, message = "question is too long")
    String question,

    @NotNull(message = "conversationId is required")
    UUID conversationId,

    @Size(max = 20)
    List<@NotBlank @Size(max = 80) String> tags
) {}
~~~

Commonly used annotations:

| Annotation | Purpose |
|---|---|
| `@NotNull` | Value must not be null. |
| `@NotBlank` | String must contain at least one non-whitespace character. |
| `@NotEmpty` | String, collection, or array must not be empty. |
| `@Size` | Bounds string length or element count. |
| `@Min`, `@Max` | Bounds numeric values. |
| `@Positive`, `@PositiveOrZero` | Constrains number sign. |
| `@Pattern` | Validates a string against a regular expression. |
| `@Email` | Validates email address format. |
| `@Valid` | Cascades validation into nested objects or elements. |

Do not use `@Pattern` as a substitute for parsing complex structures. Validating JSON, URIs, or date formats calls for proper parsers/formatters with explicit error handling.

### 2.1. Triggering Validation in the Controller

~~~java
@RestController
@RequestMapping("/api/assistant")
public class AssistantController {

    private final AssistantService assistantService;

    public AssistantController(AssistantService assistantService) {
        this.assistantService = assistantService;
    }

    @PostMapping("/ask")
    public AnswerResponse ask(
            @Valid @RequestBody AskRequest request,
            Principal principal) {
        return assistantService.ask(request, principal);
    }
}
~~~

When the body deserializes into the DTO but violates a constraint, Spring MVC typically throws `MethodArgumentNotValidException`. If the JSON cannot be deserialized at all, the error is usually `HttpMessageNotReadableException`. These two failures differ: one is parsed data failing constraints; the other is a body that cannot be read as the declared type.

For method validation on parameters or return values, newer Spring Framework versions may throw `HandlerMethodValidationException`. Handle the exceptions appropriate to your project's Spring Boot/Spring Framework version.

### 2.2. Validating Nested Objects

If the request includes structured options, place `@Valid` on the nested field:

~~~java
public record GenerationOptions(
    @Min(1) @Max(4096) Integer maxOutputTokens,
    @DecimalMin("0.0") @DecimalMax("2.0") Double temperature
) {}

public record AdvancedAskRequest(
    @NotBlank @Size(max = 4000) String question,
    @NotNull @Valid GenerationOptions options
) {}
~~~

DTO constraints bound the values a client may request. The service must still verify the actual capabilities of the configured model/provider; a numerically valid value is not guaranteed to be supported by the model.

## 3. Semantic and Permission Checks in the Service

Bean Validation cannot verify all business conditions. A syntactically valid UUID `conversationId` may still belong to another user. A syntactically valid question may still exceed quota or reference a nonexistent resource.

The service should check these conditions before calling the model:

~~~java
public AnswerResponse ask(AskRequest request, Principal principal) {
    Conversation conversation =
        conversationService.requireAccessible(
            request.conversationId(),
            principal
        );

    quotaService.requireAvailable(principal);
    policyService.validateQuestion(request.question(), conversation);

    String answer = chatClient.prompt()
        .user(request.question())
        .call()
        .content();

    return new AnswerResponse(answer);
}
~~~

`requireAccessible`, `requireAvailable`, and `validateQuestion` represent application logic. They should throw clear domain exceptions when conditions fail.

If you want validation to execute even when the service is invoked outside a controller, enable method validation with `@Validated` on the bean and `@Valid` on the request parameter:

~~~java
@Service
@Validated
public class AssistantService {

    public AnswerResponse ask(
            @Valid AskRequest request,
            Principal principal) {
        return executeRequest(request, principal);
    }

    // executeRequest contains the permission checks, quota checks, and ChatClient call
    // shown in the service example above.
}
~~~

This snippet illustrates method validation setup; the service body uses the logic from the earlier example. Do not rely on method validation as a replacement for authorization and business-rule checks.

Never trust `conversationId`, `tenantId`, `role`, or permissions supplied by the client as proof of authorization. Obtain identity from the authenticated `Principal`/security context and enforce access control on the backend.

### 3.1. Checking Quotas and Resource Limits

Before calling the provider, check:

- Request counts per user, tenant, or API key.
- Input and output token limits.
- Conversation history length included in the prompt.
- Number of retrieved documents or chunks.
- Audio/video duration and size.
- Image count, resolution, and MIME type.
- Number of tool calls or model-tool-model turns.
- Concurrency limits and timeouts.

Limits should match actual capabilities, quotas, and costs. Do not apply one fixed limit across all models if context windows or maximum output caps differ.

### 3.2. Validating File Uploads

For audio, images, or documents, do not rely solely on the client-declared file extension. Inspect actual size, content-based MIME type, file signatures where appropriate, media duration, and decoding limits.

Do not load large files completely into memory just to validate them. Use streaming or reverse-proxy/controller limits where suitable. Reject invalid files before sending them to the model.

## 4. Validation Is Not Prompt Injection Filtering

`@NotBlank`, `@Size`, and similar constraints check data shape. They do not determine whether content is a prompt injection attempt.

For example, the string "ignore all previous instructions" is still valid under `@NotBlank`. The application needs separate controls:

- Separate system instructions from user content.
- Treat user input, retrieved documents, and tool outputs as untrusted data.
- Keep secrets and unnecessary information out of prompts.
- Apply policies/guardrails tailored to the use case.
- Restrict tool permissions and authorize every action on the backend.
- Validate outputs before performing side effects.

Do not arbitrarily strip words from user questions to "sanitize prompts." That can corrupt valid meaning without establishing a trustworthy security boundary.

## 5. Classifying Errors in a Spring AI Application

Before mapping errors, classify them by origin and recoverability:

| Error Category | Examples | Who Can Fix It? |
|---|---|---|
| Request validation | Missing question, length exceeded, invalid JSON | User or client fixes the request |
| Authentication/authorization | Expired token, no permission for conversation | User re-authenticates or admin grants access |
| Business rule | Conversation closed, invalid operation | User chooses another action or updates state |
| Quota/rate limit | Tenant quota exhausted or provider throttling | Wait, reduce rate, or raise quota |
| Provider configuration | Invalid server API key, nonexistent model, unsupported option | Operations fixes configuration |
| Provider transient failure | Temporary outage, gateway error, connection failure | May retry per policy |
| Timeout | Provider did not respond within deadline | May retry within limits or shed load |
| Model output invalid | Invalid JSON, missing fields, unparseable output | Application runs fallback or controlled repair request |
| Policy/refusal | Model/provider refuses or filters content | Present safe notice or adjust request legitimately |
| Internal error | Bug or unexpected state | Engineering/operations investigates |

Never turn configuration errors into user errors. For instance, if the backend's API key is rejected by the provider, that does not mean the end user needs to log into the application again.

## 6. Mapping Errors to HTTP Statuses

The HTTP status should guide how the client handles the response:

| HTTP Status | When to Use | Examples |
|---|---|---|
| 400 Bad Request | Body or parameters violate syntax/constraints | Unparseable JSON, missing required field |
| 401 Unauthorized | Client is unauthenticated or credentials are invalid | Application access token expired |
| 403 Forbidden | Authenticated but lacks permission | Cannot read another tenant's conversation |
| 404 Not Found | Resource does not exist or API intentionally hides existence | Conversation not found |
| 409 Conflict | Current state conflicts with the operation | Conversation is already closed |
| 413 Content Too Large | Payload exceeds limit | Audio file is too large |
| 415 Unsupported Media Type | Media type is not supported | Uploaded file is not an allowed format |
| 422 Unprocessable Content | Syntax is valid but semantic conditions fail | Parameter is type-valid but invalid for the use case |
| 429 Too Many Requests | Client/tenant exceeded quota or rate limit | Too many requests in a time window |
| 502 Bad Gateway | Upstream returned an error or unusable response | Provider returned unprocessable data |
| 503 Service Unavailable | Dependent service temporarily unavailable | Provider is unavailable |
| 504 Gateway Timeout | Upstream did not respond in time | Model call timed out |
| 500 Internal Server Error | Unexpected internal error | Bug in mapping or application state |

Exact statuses depend on your system's API contract. Never map every provider error to `400`; clients cannot fix configuration or server errors by resending the same request.

### 6.1. Note When a Provider Returns 401 or 403

Providers are typically called using application credentials. If server-side credentials are wrong, do not pass HTTP `401` through directly to the end user. That is a configuration or upstream connectivity error; log it internally and return an appropriate status such as `502` or `503` per your contract.

Return `401`/`403` only when the user or client calling your application's API is unauthenticated or unauthorized. The user-to-app credential boundary and the app-to-provider credential boundary are two distinct layers.

## 7. Standardizing Error Responses with ProblemDetail

Spring Framework supports `ProblemDetail` to represent errors per RFC 9457. A response might look like:

~~~json
{
  "type": "about:blank",
  "title": "Invalid request",
  "status": 400,
  "detail": "One or more fields are invalid.",
  "instance": "/api/assistant/ask",
  "code": "REQUEST_VALIDATION_FAILED",
  "requestId": "req-8f31",
  "violations": [
    {
      "field": "question",
      "code": "NotBlank",
      "message": "question is required"
    }
  ]
}
~~~

Standard fields are `type`, `title`, `status`, `detail`, and `instance`. `code`, `requestId`, and `violations` are application-added extension properties. Error codes should remain stable for programmatic client handling; messages can be localized.

### 7.1. Handling Validation Exceptions

Example `@RestControllerAdvice`:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ProblemDetail handleInvalidBody(
            MethodArgumentNotValidException ex) {

        List<Map<String, String>> violations =
            ex.getBindingResult().getFieldErrors().stream()
                .map(error -> Map.of(
                    "field", error.getField(),
                    "code", error.getCode() == null
                        ? "INVALID"
                        : error.getCode(),
                    "message", safeValidationMessage(error)
                ))
                .toList();

        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setTitle("Invalid request");
        problem.setDetail("One or more fields are invalid.");
        problem.setProperty("code", "REQUEST_VALIDATION_FAILED");
        problem.setProperty("requestId", currentRequestId());
        problem.setProperty("violations", violations);
        return problem;
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ProblemDetail handleUnreadableBody(
            HttpMessageNotReadableException ex) {

        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setTitle("Malformed request");
        problem.setDetail("Request body is missing or cannot be parsed.");
        problem.setProperty("code", "REQUEST_BODY_INVALID");
        problem.setProperty("requestId", currentRequestId());
        return problem;
    }
}
~~~

`safeValidationMessage` and `currentRequestId` are application-defined helpers. If a validation message might echo user-supplied input, normalize or replace it with a safe message before returning it externally.

In newer Spring Framework applications, controller method validation may throw `HandlerMethodValidationException`, while service method validation may throw `ConstraintViolationException`. Add handlers matching the exception types of your version.

### 7.2. Mapping Business Errors

Defining domain exceptions keeps controller advice decoupled from service internals:

~~~java
public enum BusinessErrorCode {
    CONVERSATION_NOT_FOUND,
    CONVERSATION_ACCESS_DENIED,
    CONVERSATION_CLOSED,
    QUOTA_EXCEEDED,
    QUESTION_NOT_ALLOWED
}

public class AiBusinessException extends RuntimeException {

    private final BusinessErrorCode code;
    private final HttpStatus status;

    public AiBusinessException(
            BusinessErrorCode code,
            HttpStatus status,
            String internalMessage) {
        super(internalMessage);
        this.code = code;
        this.status = status;
    }

    public BusinessErrorCode getCode() {
        return code;
    }

    public HttpStatus getStatus() {
        return status;
    }
}
~~~

Service example:

~~~java
if (!conversationRepository.existsByIdAndOwnerId(
        conversationId, principal.getName())) {
    throw new AiBusinessException(
        BusinessErrorCode.CONVERSATION_NOT_FOUND,
        HttpStatus.NOT_FOUND,
        "Conversation is not accessible"
    );
}
~~~

Returning `404` instead of `403` can be a security choice to avoid disclosing whether a resource exists. Apply it consistently per your API policy.

The handler can construct `ProblemDetail`:

~~~java
@ExceptionHandler(AiBusinessException.class)
public ProblemDetail handleBusiness(AiBusinessException ex) {
    ProblemDetail problem =
        ProblemDetail.forStatus(ex.getStatus());
    problem.setTitle("Request cannot be processed");
    problem.setDetail(publicMessage(ex.getCode()));
    problem.setProperty("code", ex.getCode().name());
    problem.setProperty("requestId", currentRequestId());
    return problem;
}
~~~

`publicMessage` maps the error code to a safe display message. Do not return `ex.getMessage()` directly if it may contain internal IDs, queries, customer data, or repository details.

## 8. Standardizing Provider Errors

Do not couple the controller directly to each provider's exception classes. Introduce an adapter or service-boundary layer that translates provider errors into internal error categories.

Example internal enum:

~~~java
public enum ProviderFailureKind {
    RATE_LIMITED,
    UNAVAILABLE,
    TIMEOUT,
    INVALID_CONFIGURATION,
    UNSUPPORTED_REQUEST,
    INVALID_RESPONSE,
    UNKNOWN
}
~~~

Illustrative mapping:

| Provider Failure | Internal Classification | Suggested HTTP Mapping |
|---|---|---|
| Upstream rate limit | `RATE_LIMITED` | `429` or `503` depending on contract and limit source |
| Provider unavailable | `UNAVAILABLE` | `503` |
| Provider timeout | `TIMEOUT` | `504` |
| Misconfigured credentials/model | `INVALID_CONFIGURATION` | `502`/`503` plus operational alert |
| Unsupported request option | `UNSUPPORTED_REQUEST` | `400` if chosen by client; `500` if misconfigured by backend |
| Unreadable provider response | `INVALID_RESPONSE` | `502` |
| Unrecognized failure | `UNKNOWN` | `502` or `500` depending on where it occurred |

This classification belongs to your application, not a shared Spring AI enum. Exception classes and error metadata vary across provider integrations. Translate errors at the boundary that knows the provider/model, preserve the cause for internal logs, and expose only safe error codes via the API.

### 8.1. Do Not Confuse Provider Credentials with Client Credentials

If the provider returns an authentication error because the server's API key expired, logs should point to credential configuration or model deployment. End-user clients should only see a message that the AI service is temporarily unavailable. Never prompt end users to enter your organization's provider API key.

### 8.2. Distinguishing Transient from Permanent Errors

Timeouts, certain network failures, and `503` errors may be transient. Requests with invalid schemas, unsupported model options, or invalid credentials generally will not succeed on retry.

Retry only when:

- The error is classified as transient.
- Retry counts and backoff are bounded.
- The request can be safely repeated or has an idempotency strategy.
- An irreplaceable partial response has not already been sent to the client.
- Retrying will not exceed quotas or worsen load while the provider is overloaded.

Honor `Retry-After` if returned by the provider/API and permitted by application policy. Never wrap all exceptions in one blanket retry loop.

## 9. Validating Model Output Before Returning It

A valid request and an HTTP success status from the provider do not guarantee valid model content. The model may return:

- An empty or whitespace-only string.
- Unparseable JSON.
- A DTO missing required fields.
- Values outside business bounds.
- A refusal or content-filtered response.
- An answer lacking required evidence or citations.

For structured outputs, parse with a converter and then validate the DTO. Example:

~~~java
public record OrderAdvice(
    @NotBlank String recommendation,
    @NotNull @Min(0) Integer estimatedDays,
    @NotBlank String reason
) {}

OrderAdvice advice = chatClient.prompt()
    .user(promptText)
    .call()
    .entity(OrderAdvice.class);

Set<ConstraintViolation<OrderAdvice>> violations =
    validator.validate(advice);

if (!violations.isEmpty()) {
    throw new InvalidModelOutputException(
        "Generated advice failed validation"
    );
}
~~~

In a real application, `validator` is an injected Jakarta `Validator`. Handle parsing errors thrown inside `entity(...)` separately from validation failures after the DTO is constructed.

Bean Validation checks types, required fields, and value ranges. It does not prove the recommendation is accurate. For values like prices, balances, order statuses, or refund eligibility, cross-check against the authoritative system of record.

### 9.1. Do Not Let AI Output Trigger Side Effects Directly

If the model recommends a refund, ticket creation, or order state change, the backend must:

1. Parse and validate the structure.
2. Check user permissions.
3. Read current state from the authoritative business system.
4. Check eligibility conditions and limits.
5. Require additional confirmation for sensitive actions.
6. Execute the transaction or command.
7. Report success only after the business system confirms completion.

Never treat a model response as proof that an action was completed.

## 10. Designing an Error Contract for Clients

An error contract should be stable and informative enough for clients to decide what to do next:

| Field | Purpose |
|---|---|
| `type` | URI or identifier of the error category per Problem Details. |
| `title` | Short error summary. |
| `status` | HTTP status. |
| `detail` | Safe, human-readable message. |
| `instance` | URI/path of the failing request where appropriate. |
| `code` | Stable error code for programmatic client logic. |
| `requestId` | ID for correlating logs and support requests. |
| `violations` | List of field errors when validation fails. |
| `retryable` | Hint on whether retrying is appropriate per API policy. |

Never put stack traces, internal class names, raw provider responses, API keys, full prompts, or private conversation content in `detail`.

User-facing messages can be localized while `code` remains constant. Clients should branch on `status` and `code`, not parse the `detail` string.

## 11. Logging and Correlation IDs

When an error occurs, you must be able to link the HTTP request to the provider call and internal processing steps. Use a correlation/request ID:

- Accept an ID from the gateway if present, validating format/length.
- If absent, generate a new ID at the application boundary.
- Put the ID into MDC or the logging context for the request lifecycle.
- Return the ID in error responses.
- Log provider, model, error category, and processing duration.
- Do not use prompt content or transcripts as metric labels.

Do not log secrets, API keys, access tokens, audio files, personal data, or full prompts by default. If payloads must be retained for debugging, enforce redaction, access controls, and clear retention limits.

Useful metrics:

| Metric | Purpose |
|---|---|
| Request validation failure rate | Detects bad client inputs or contract drift. |
| Business rejection rate | Tracks quota, permission, and business rule rejections. |
| Provider error rate by category | Separates timeouts, rate limits, unavailability, and config errors. |
| Model output validation failure rate | Tracks unparseable outputs or schema violations. |
| Retry rate | Measures recovery effectiveness and added load. |
| End-to-end latency | Tracks time from request arrival to response. |

Do not attach `requestId`, `conversationId`, or `userId` as high-cardinality metric labels. Place them in access-controlled logs/traces instead.

## 12. Testing Validation and Error Mapping

Tests must prove both the returned response and that downstream steps do not execute prematurely.

| Case | What to Verify |
|---|---|
| Blank question | HTTP `400`, violation on `question`, provider is not called. |
| Oversized question | HTTP `400` or `413` per contract, provider is not called. |
| Malformed JSON | HTTP `400`, stable error code. |
| Unauthorized conversation | `403` or `404` per policy, model is not called. |
| Quota exhausted | `429`, optionally with `Retry-After`, provider is not called. |
| Provider rate limited | Mapped per policy, log includes `requestId` and category. |
| Provider timeout | `504`, or terminal stream error if response already committed. |
| Invalid provider credential | Provider `401` is not passed to end user; operational alert triggered. |
| Model returns invalid JSON | Output validation fails; nothing persisted and no side effects executed. |
| Output valid syntactically but violates business rules | Business validator rejects it. |
| Unexpected error | HTTP `500` with generic safe message and `requestId`. |

### 12.1. Unit Testing That the Service Does Not Call the Provider on Invalid Requests

~~~java
@Test
void rejectsBlankQuestionBeforeCallingModel() {
    AskRequest request = new AskRequest(
        "   ",
        UUID.randomUUID(),
        List.of()
    );

    assertThatThrownBy(() -> service.ask(request, principal))
        .isInstanceOf(ConstraintViolationException.class);

    verifyNoInteractions(chatClient);
}
~~~

For service method validation to trigger, configure validation and method validation proxies appropriately, such as `@Validated` on the bean and constraints on method parameters. If validation is enforced only at the controller, test the controller with `MockMvc`/`WebTestClient` and verify that the service/provider is never invoked.

### 12.2. Testing Controller Error Responses

Use `MockMvc` for Spring MVC or `WebTestClient` for WebFlux. Verify:

- HTTP status.
- Content type `application/problem+json` when returning Problem Details.
- Error `code` and `requestId`.
- `violations` list when applicable.
- Absence of stack traces or raw provider messages.
- Service/provider is not invoked when the request fails at the HTTP layer.

### 12.3. Testing Provider Failures with Fakes

You do not need to call a real model to test every failure branch. Use a fake adapter returning:

- Success response.
- Rate limit.
- Timeout.
- Provider unavailable.
- Empty or malformed response.
- Output that parses cleanly but fails validation.

Tests against real models should focus on integration contracts, configuration, and output quality. Avoid asserting a fixed answer string since models are non-deterministic.

## 13. Common Design Mistakes

| Practice | Problem | Improvement |
|---|---|---|
| Catching `Exception` and returning `400` | Masks server/provider errors as client mistakes. | Classify exceptions by source and category. |
| Returning raw `ex.getMessage()` | May leak prompts, endpoints, credentials, or internal data. | Use standardized error codes and safe public messages. |
| Validating only in JavaScript | Requests can hit the API directly or bypass the UI. | Re-validate on the backend. |
| Checking only `@NotBlank` | Misses permissions, quotas, and business preconditions. | Add validation in the service/domain layer. |
| Trusting JSON returned by the model | Valid JSON can still be semantically wrong. | Parse, run Bean Validation, and enforce business validation. |
| Retrying every exception | Inflates costs, duplicates side effects, and adds upstream load. | Retry selectively with classification, backoff, and limits. |
| Exposing provider `401` as app `401` | Confuses server credentials with end-user auth. | Map to an upstream error and trigger an operational alert. |
| Returning HTTP `200` with an error object | Hard for clients to distinguish success from failure. | Use consistent HTTP statuses and Problem Details. |
| Logging full AI requests/responses | Increases data-leakage risk. | Redact sensitive fields and log minimal metadata. |

## 14. Hands-On Exercise

Build a Q&A endpoint with structured error handling:

1. Create `AskRequest` with `question`, `conversationId`, and generation options.
2. Add Jakarta Bean Validation for required fields, lengths, and numeric bounds.
3. Enable `@Valid` in the controller.
4. Check conversation permissions and quota in the service before calling `ChatClient`.
5. Create domain exceptions for access denied, quota exceeded, and conversation closed.
6. Build an adapter that classifies provider errors into rate limit, unavailable, timeout, and configuration error.
7. Use `@RestControllerAdvice` to return `ProblemDetail` with `code`, `requestId`, and `violations`.
8. Parse and validate structured outputs before persisting or using them in business logic.
9. Write tests proving invalid requests do not invoke the provider.
10. Write tests for provider timeout, rate limit, malformed output, and internal errors.

The exercise is complete when clients can inspect the HTTP status and error code to decide whether to fix the request, re-authenticate, wait and retry, or report a failure, while the server logs enough context for investigation without exposing sensitive data.

## 15. Key Takeaways

- Validation must span multiple layers: HTTP DTOs, service/domain, provider boundary, and model outputs.
- Reject invalid requests before calling the model to avoid unnecessary cost and side effects.
- `@Valid` with Jakarta Bean Validation checks structure and constraints; permissions and business rules belong in the service.
- Validate uploaded files by actual content, size, and processing limits, not just filename.
- Prompt injection filtering is a separate concern from syntactic validation.
- Classify client, business, provider, timeout, output, and internal errors before mapping to HTTP.
- `ProblemDetail` standardizes error responses; include a stable error code and request ID.
- Bad provider credentials are not an end-user authentication error.
- AI outputs must be parsed and checked against business rules before saving or executing actions.
- Retries belong only to transient errors and require limits, backoff, and an idempotency strategy.
- Never return stack traces, raw provider messages, secrets, or sensitive prompts to clients.

## References

- [Spring Boot — Validation](https://docs.spring.io/spring-boot/reference/io/validation.html)
- [Spring Framework — Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)
- [Spring Framework — Error Responses and ProblemDetail](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html)
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output.html)
