# Classifying Configuration, Authentication, Connection, Model, and Conversion Errors

## Learning Objectives

After this lesson, you will be able to:

- Classify errors occurring before, during, and after calling a model in a Spring AI application.
- Distinguish configuration, authentication, connection, service limit, model, and output conversion errors.
- Normalize provider errors into internal error types so services do not depend on a single provider.
- Choose the appropriate action: fix the request, reject, perform bounded retry, fallback, or escalate for review.
- Map internal errors to safe and diagnosable HTTP responses.
- Test error classification, retryability, logging, and interrupted streaming scenarios.

## 1. Why Classify Errors?

A `ChatModel` or `ChatClient` call can fail at multiple stages. An API key may be missing, DNS may fail to resolve, a provider may rate limit, a model may reject parameters, or the response may fail to convert into the Java type expected by the application.

If all errors are handled with a single `catch (Exception)` returning the same message, the application will struggle to distinguish user-fixable errors from infrastructure errors requiring operations team intervention. Retrying also becomes error-prone: retrying a malformed request does not help, whereas a transient connection error may recover after a delay.

A sound error-handling strategy should answer four questions:

1. Which layer did the error occur in?
2. Is the root cause recoverable?
3. Can we retry or fallback without repeating side effects or violating policies?
4. What information should be returned to the caller, and what must only be logged internally?

In Spring AI, concrete exceptions can vary across providers, HTTP clients, and framework versions. Therefore, you should classify by the semantic meaning of the error and map concrete exceptions in an adapter, rather than coupling all business logic to the exception names of a single SDK.

## 2. Error Class Map

| Error Class | Examples | Retryable? | Typical Appropriate Action |
| --- | --- | --- | --- |
| Configuration | Missing API key, wrong base URL, model ID, or timeout config. | Usually no. | Fail fast on startup or report configuration error to operations. |
| Authentication & Authorization | Invalid API key, expired token, account lacks permission to use model. | No unless credentials/permissions change. | Verify secret, scope, and access permissions. |
| Request Size | Uploaded file, prompt, or context exceeds limit. | No. | Reduce data or split the task per the contract. |
| Connection | DNS, TLS, connection reset, socket timeout. | Possibly, if transient and within deadline. | Bounded retry, check network and timeouts. |
| Service Limits | Rate limit, quota, concurrency limit. | Conditionally. | Respect `Retry-After`, backoff, and quota. |
| Request/Model | Model does not exist, context too long, unsupported parameter. | Usually no. | Fix request, capability, or model configuration. |
| Provider | Service 5xx, gateway error, or maintenance. | Possibly, per policy. | Bounded retry, circuit breaker, or safe fallback. |
| Conversion | Malformed JSON, missing field, wrong type, empty response. | Do not auto-retry the same request indefinitely. | Inspect output, fix contract, or attempt bounded repair. |
| Business/Safety | Output violates schema, policy, or permissions. | Not a network error. | Reject, review, or handle according to business policy. |

The HTTP codes in the table are only common signals. Providers may use custom status or error codes; the adapter must rely on the API contract and actual response information.

## 3. Distinguishing Errors Before and After Sending the Request

Configuration or validation errors can be detected before the request leaves the application. These errors typically do not require calling the provider.

Connection or provider errors occur while sending the request or waiting for the response. Conversion errors typically occur after the application has received the response content but cannot map it to the required data type.

```mermaid
flowchart TD
    A[Receive request] --> B[Validate input and policy]
    B --> C{Valid configuration?}
    C -- No --> X[Configuration error]
    C -- Yes --> D[Build Prompt and options]
    D --> E[Call ChatModel / ChatClient]
    E --> F{Request reached provider?}
    F -- No --> G[Connection or timeout error]
    F -- Yes --> H{Provider accepted?}
    H -- No --> I[Authentication, quota, model, or request error]
    H -- Yes --> J[Receive ChatResponse]
    J --> K[Parse or convert output]
    K --> L{Valid output?}
    L -- No --> M[Conversion or validation error]
    L -- Yes --> N[Return result]
```

Identifying the stage helps select the right action. For example, a `401` error from the provider is a credential error between the server and the provider; it does not mean the end user needs to log back in to your application.

## 4. Configuration Errors

Configuration errors typically surface at application startup or when constructing a request. Examples:

- Missing API key or reading the wrong environment variable name.
- Incorrect base URL or pointing to a non-existent environment.
- Misspelled model ID or missing from the account.
- Invalid timeout, retry, or connection pool configuration.
- Options configuration containing values outside the range allowed by the provider.
- Multiple provider beans competing for the same type or wrong qualifier.

Detect checkable errors as early as startup. Use `@ConfigurationProperties` with validation to check required fields and value ranges. Do not wait until the first request to discover a missing API key.

Example of application-specific configuration:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.ai")
public record AiClientProperties(
        @NotBlank String model,
        @Positive int connectTimeoutSeconds,
        @Positive int responseTimeoutSeconds) {
}
```

For validation to be enforced, the application must register the configuration properties and appropriate validation dependencies. Secrets are usually bound from a secret store or environment variables; do not include secret values in the record `toString()`, startup logs, or error messages.

YAML example:

```yaml
app:
  ai:
    model: ${AI_MODEL}
    connect-timeout-seconds: 5
    response-timeout-seconds: 45
```

If the `AI_MODEL` variable is missing, the application should fail at startup naming the missing configuration property without printing credentials or the entire environment. The property name `app.ai` is an application-defined example, not a mandatory Spring AI namespace.

## 5. Authentication and Authorization Errors

Providers typically authenticate requests using an API key, OAuth token, or custom mechanism. Common scenarios:

- Missing or invalid credential.
- Expired token or wrong audience/scope.
- Credential belongs to a different project or organization.
- Account lacks permission to use the model/deployment.
- Secret was rotated, but the application still holds the old value.

When encountering an authentication error from the provider, check the secret source, token expiration, scope, and model permissions. Do not continuously retry with the same invalid credential.

Distinguish two authentication boundaries:

| Boundary | Examples | How to Respond |
| --- | --- | --- |
| User → Application | Expired session, invalid JWT, or missing permission to call endpoint. | Return `401` or `403` per the application's security mechanism. |
| Application → Provider | Invalid server API key or missing model permission. | Log sanitized upstream error; usually return a gateway/service error to the caller, without asking the user to log in again. |

Never log API keys, access tokens, authorization headers, or URLs containing secrets. When investigation is needed, log a non-sensitive credential reference name or secret version if the secret management system supports it.

## 6. Connection and Timeout Errors

Connection errors can occur before the request reaches the provider or while waiting for the response:

- DNS lookup failure.
- Unable to connect to host or port.
- TLS handshake/certificate validation failure.
- Connection reset or unexpected socket closure.
- Read timeout when the model responds slowly.
- Proxy, firewall, or gateway closing the connection.

Not all timeouts are the same. Connect timeout limits connection establishment time; response/read timeout limits the time waiting for data; business deadline limits the total time the application allocates for a request.

Configure limits appropriate for prompt length and task type. A long analysis request may need a larger response timeout than a short classification task. Also set an overall limit so requests do not hold resources indefinitely.

When investigating, log the correlation ID, provider, model, timeout stage, and elapsed wait time. Do not log prompt contents or sensitive headers merely for network diagnostics.

## 7. Rate Limits, Quotas, and Provider Errors

Providers may reject requests when exceeding requests per minute, tokens per minute, account quota, or concurrency limits. Some APIs return `429` and a `Retry-After` header; others use custom error codes.

Handling principles:

- If `Retry-After` is present, respect the duration requested by the provider.
- If absent, use exponential backoff with jitter.
- Cap the number of attempts and total retry duration.
- Limit concurrency in the application to avoid repeatedly exceeding quota.
- Track quota by project, model, or tenant if provided by the provider.
- Do not retry fixed quota exhaustion or billing limit errors as if they were transient errors.

Provider `5xx` errors can be transient, but the next call is not guaranteed to succeed. Use a circuit breaker to stop flooding a failing provider with requests. Only fallback if the alternative model is permitted to process the data and meets required capabilities.

## 8. Request and Model Errors

Some errors stem not from infrastructure, but from the request or the selected model:

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Model not found | Wrong model ID or deployment, model removed. | Fix model ID and verify access permissions. |
| Context length exceeded | Prompt, history, or documents too long. | Trim context, chunk/split documents, or choose a model with a suitable limit. |
| Unsupported parameter | Model does not support temperature, top-p, seed, or sent option. | Check capability profile and drop/change the option per policy. |
| Invalid request | Message or content part does not match schema. | Validate request before calling the provider. |
| Unsupported modality | Model only accepts text while request includes image/audio. | Choose a modality-capable model/endpoint or adapt the task. |
| Content refusal | Model refuses a request under safety policy. | Handle as a valid refusal result; do not treat as a connection error to retry. |
| Output incomplete | Model terminated due to token limit or finish reason. | Check finish reason, output limit, and task contract. |

`4xx` errors usually require fixing the request or configuration and should not be retried blindly. However, exact classification must rely on error codes and the provider contract, not solely on status codes.

A model content refusal may be represented as a valid response rather than an exception. The application must detect refusal/finish reason statuses if supplied by the provider and handle them per safety policy.

## 9. Output Conversion Errors

Conversion errors occur when the application receives a response but cannot use it as the desired data type. Examples:

- Invalid JSON or JSON wrapped in Markdown fences.
- Missing required field in a record.
- Enum value outside the declared domain.
- Number returned as an unparseable string.
- Empty or truncated response.
- Syntactically valid structured output that violates business rules.

You should distinguish:

1. **Parse/conversion error:** unable to construct an object from the response content.
2. **Schema validation error:** object is constructed but fails type/field constraints.
3. **Business validation error:** object has valid structure, but values violate business rules or data sources.

For instance, `ProductSuggestion` may parse successfully yet contain a negative price or a non-existent product code. A converter cannot independently verify that such data is real.

For structured output, use clear schema/format instructions, validate after conversion, and retain raw responses in a secure log area only when justified. Do not return stack traces or raw provider responses to clients.

If using an output repair mechanism, cap the number of attempts, send back only the necessary structural errors, and never let the model decide on a transaction or side effect based on unvalidated output.

## 10. Normalizing Provider Errors into Internal Error Types

Each provider adapter should translate its specific errors into an internal error type. Example error model:

```java
public enum AiFailureKind {
    INVALID_INPUT,
    INPUT_TOO_LARGE,
    CONFIGURATION,
    PROVIDER_AUTHENTICATION,
    CONNECTION,
    TIMEOUT,
    RATE_LIMITED,
    MODEL_NOT_FOUND,
    UNSUPPORTED_CAPABILITY,
    PROVIDER_UNAVAILABLE,
    OUTPUT_CONVERSION,
    EMPTY_RESPONSE,
    UNKNOWN
}
```

The internal exception can hold the failure kind, retryability, and a safe error code:

```java
public final class AiServiceException extends RuntimeException {

    private final AiFailureKind kind;
    private final boolean retryable;
    private final String safeCode;

    public AiServiceException(
            AiFailureKind kind,
            boolean retryable,
            String safeCode,
            String message,
            Throwable cause) {
        super(message, cause);
        this.kind = kind;
        this.retryable = retryable;
        this.safeCode = safeCode;
    }

    public AiFailureKind getKind() {
        return kind;
    }

    public boolean isRetryable() {
        return retryable;
    }

    public String getSafeCode() {
        return safeCode;
    }
}
```

The `message` inside the exception is for internal use only and should not contain credentials or raw prompts. `safeCode` is a stable code used by handlers and logs, such as `AI_PROVIDER_TIMEOUT`.

The provider adapter is responsible for identifying concrete exceptions. One adapter may observe HTTP errors, SDK exceptions, or HTTP client errors; another adapter may represent them differently. Normalizing at the boundary shields the service layer from knowing every external exception type.

Example translator receiving an error description extracted from the provider by the adapter:

```java
public record ProviderFailure(
        Integer statusCode,
        String providerCode,
        boolean connectionFailure,
        boolean timeout,
        boolean quotaExhausted) {
}

public class ProviderFailureTranslator {

    public AiServiceException translate(ProviderFailure failure, Throwable cause) {
        if (failure.timeout()) {
            return new AiServiceException(AiFailureKind.TIMEOUT, true,
                    "AI_PROVIDER_TIMEOUT", "Provider response timed out", cause);
        }

        if (failure.connectionFailure()) {
            return new AiServiceException(AiFailureKind.CONNECTION, true,
                    "AI_PROVIDER_CONNECTION", "Provider connection failed", cause);
        }

        Integer status = failure.statusCode();
        if (status == null) {
            return new AiServiceException(AiFailureKind.UNKNOWN, false,
                    "AI_UNKNOWN_FAILURE", "Unclassified provider failure", cause);
        }

        if (status == 401 || status == 403) {
            return new AiServiceException(AiFailureKind.PROVIDER_AUTHENTICATION, false,
                    "AI_PROVIDER_AUTH", "Provider authentication failed", cause);
        }

        if (status == 429) {
            boolean retryable = !failure.quotaExhausted();
            return new AiServiceException(AiFailureKind.RATE_LIMITED, retryable,
                    "AI_RATE_LIMITED", "Provider rate limit reached", cause);
        }

        if (status >= 500 && status <= 599) {
            return new AiServiceException(AiFailureKind.PROVIDER_UNAVAILABLE, true,
                    "AI_PROVIDER_UNAVAILABLE", "Provider is temporarily unavailable", cause);
        }

        if ("model_not_found".equals(failure.providerCode())) {
            return new AiServiceException(AiFailureKind.MODEL_NOT_FOUND, false,
                    "AI_MODEL_NOT_FOUND", "Configured model is unavailable", cause);
        }

        if ("unsupported_parameter".equals(failure.providerCode())) {
            return new AiServiceException(AiFailureKind.UNSUPPORTED_CAPABILITY, false,
                    "AI_UNSUPPORTED_OPTION", "Provider does not support a requested option", cause);
        }

        if (status == 413) {
            return new AiServiceException(AiFailureKind.INPUT_TOO_LARGE, false,
                    "AI_INPUT_TOO_LARGE", "Provider rejected an oversized request", cause);
        }

        if (status == 404) {
            return new AiServiceException(AiFailureKind.CONFIGURATION, false,
                    "AI_ENDPOINT_NOT_FOUND", "Provider endpoint or deployment was not found", cause);
        }

        if (status == 400 || status == 422) {
            return new AiServiceException(AiFailureKind.INVALID_INPUT, false,
                    "AI_REQUEST_REJECTED", "Provider rejected the request", cause);
        }

        return new AiServiceException(AiFailureKind.UNKNOWN, false,
                "AI_UNKNOWN_FAILURE", "Unclassified provider failure", cause);
    }
}
```

`ProviderFailure` is an application-defined intermediate type; the adapter must extract `statusCode`, `providerCode`, `Retry-After`, and quota state from the real response when available. The classification order in the example is illustrative: some providers use different status or error codes, so verified specific error codes should take precedence. A `429` error caused by exhausted quota is marked non-retryable; temporary rate limits can be retried according to the provider's allowed window.

## 11. Classification and Retryability Rules

Example general mapping table:

| Upstream Signal | Internal Type | Default Retry |
| --- | --- | --- |
| Missing/invalid startup configuration | `CONFIGURATION` | No |
| Provider returns 401/403 | `PROVIDER_AUTHENTICATION` | No |
| Provider rejects oversized payload | `INPUT_TOO_LARGE` | No |
| Transient DNS/connect reset | `CONNECTION` | Conditional |
| Read/deadline timeout | `TIMEOUT` | Conditional |
| 429 or rate limit | `RATE_LIMITED` | Conditional, per `Retry-After` |
| Non-existent Model ID | `MODEL_NOT_FOUND` | No |
| Unsupported parameter or modality | `UNSUPPORTED_CAPABILITY` | No |
| Provider 5xx | `PROVIDER_UNAVAILABLE` | Conditional |
| Unparseable JSON/record | `OUTPUT_CONVERSION` | Do not auto-retry the same request indefinitely |
| Empty response outside contract | `EMPTY_RESPONSE` | Depends on cause and policy |

These are defaults for policy design, not absolute rules for every provider. The adapter must read the error code and context to determine the cause. For example, a `429` from a short burst can be retried after `Retry-After`, whereas an exhausted monthly quota may require stopping and alerting operations.

Do not mark every `RuntimeException` as retryable. Programming errors, validation errors, and configuration errors do not vanish on retry.

## 12. Bounded Retry and Idempotency

Retry is suited for transient errors, but it can increase costs or repeat side effects if uncontrolled.

A retry policy should specify:

- Which error kinds are eligible for retry.
- Maximum number of attempts.
- Exponential backoff and jitter.
- Overall deadline for the entire request.
- How to handle `Retry-After`.
- Stop conditions when the client cancels the request or the deadline expires.
- Idempotency of downstream steps.

Example reactive pipeline using Reactor:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<String> answer = callModelReactive(prompt)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(300))
                .maxBackoff(Duration.ofSeconds(3))
                .jitter(0.5)
                .filter(error -> error instanceof AiServiceException aiError
                        && aiError.isRetryable()));
```

This example only illustrates retry for a reactive publisher and requires a `callModelReactive(...)` returning `Mono<String>`. For synchronous APIs, use an appropriate retry mechanism at the service or resilience layer. Do not enable retries at multiple layers simultaneously without calculating the total attempts the provider may receive.

If a request involves tool calls or data-writing steps, determine whether side effects have already occurred before retrying. Use an idempotency key or transaction/workflow state when appropriate. Text generation by a model does not inherently create side effects, but tools executed by the application might send emails, create orders, or mutate data.

## 13. Fallback and Circuit Breaker

Fallback can keep requests flowing when the primary model/provider is temporarily unavailable. However, the backup model must satisfy the same conditions:

- Permitted to process the same data classification and storage region.
- Supports required capabilities such as structured output, streaming, or vision.
- Has valid access permissions and quota.
- Meets output contracts and safety policies.
- Fits within the request's budget and deadline.

Do not fall back from an internal model to a public provider if data is not permitted to leave the internal environment. Do not fall back to a text-only model when the request requires image processing.

A circuit breaker tracks consecutive failures of a provider and temporarily halts sending requests to that destination. When the breaker opens, a router may pick a fallback candidate if policy permits, or return a service unavailable error. A circuit breaker does not replace retry; the two mechanisms solve different problems.

## 14. Mapping Errors to HTTP Responses

Do not expose raw provider exceptions to the public API. Use a stable error contract so clients can handle errors by error code.

Example using `ProblemDetail` in Spring Framework 6+:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class AiExceptionHandler {

    @ExceptionHandler(AiServiceException.class)
    public ResponseEntity<ProblemDetail> handle(AiServiceException error) {
        HttpStatus status = switch (error.getKind()) {
            case INVALID_INPUT -> HttpStatus.BAD_REQUEST;
            case INPUT_TOO_LARGE -> HttpStatus.PAYLOAD_TOO_LARGE;
            case RATE_LIMITED -> HttpStatus.TOO_MANY_REQUESTS;
            case TIMEOUT -> HttpStatus.GATEWAY_TIMEOUT;
            case CONFIGURATION -> HttpStatus.SERVICE_UNAVAILABLE;
            case PROVIDER_AUTHENTICATION,
                 CONNECTION,
                 MODEL_NOT_FOUND,
                 UNSUPPORTED_CAPABILITY,
                 PROVIDER_UNAVAILABLE,
                 OUTPUT_CONVERSION,
                 EMPTY_RESPONSE -> HttpStatus.BAD_GATEWAY;
            case UNKNOWN -> HttpStatus.INTERNAL_SERVER_ERROR;
        };

        ProblemDetail body = ProblemDetail.forStatusAndDetail(
                status, "Unable to process the AI request at this time.");
        body.setTitle("AI request failed");
        body.setProperty("code", error.getSafeCode());

        return ResponseEntity.status(status).body(body);
    }
}
```

The mapping above is an example for synchronous APIs. Applications may choose `503` for a temporarily unavailable provider or another status per the API contract. Provider authentication errors are server-to-upstream failures, so do not return `401` to end users as if their credentials were invalid.

Do not include `error.getMessage()`, stack traces, provider response bodies, API keys, or prompts in `ProblemDetail`. You may add a correlation ID for users to provide when requesting support.

For input validation errors, return actionable fields and error codes without leaking internal data. For content refused by the model under safety policy, return an appropriate business status rather than lumping it into a gateway error.

## 15. Error Handling in Streaming

With `Flux<String>`, errors can occur before the first chunk or after partial content has been sent. Before the response starts, the server can return a standard error status. Once the HTTP response has committed, the server usually cannot change the status code; the client may only observe the stream ending abnormally.

If the UI needs to distinguish successful completion from an error, define a clear event contract, such as `delta`, `completed`, and `error`. Do not inject technical error messages into the text stream as though they were the model's answer.

Do not retry the entire stream after partial content has already been emitted if the client will append the retry output onto the previous output. If retry is allowed, mark a new attempt and require the client to reset content or open a new stream.

When a client cancels, stop downstream work and release resources if the adapter supports it. Do not record cancellation errors as a provider outage when the cause is the user closing the connection.

## 16. Logging, Metrics, and Tracing

Logs must be sufficient for investigation without becoming a store of sensitive data.

Typically useful information:

- Correlation ID or trace ID.
- Selected provider, model, and logical endpoint.
- Internal error kind and sanitized upstream error code.
- Upstream HTTP status if available.
- Connection time, response wait time, and total latency.
- Retry count, fallback usage, and circuit breaker state.
- Token usage or request ID if returned by the provider.
- Policy version and task type.

Do not log API keys, authorization headers, raw prompts, full responses, audio bytes, or personal data by default. If samples must be stored for evaluation, enforce masking, access controls, clear purpose, and retention limits.

Metrics should track error rates by kind, provider, and model; p50/p95/p99 latency; rate limits; retry counts; fallback rate; and output conversion failure rate. Avoid using user ID or prompt text as high-cardinality labels.

## 17. Testing Error Classification and Handling

Test each error class individually instead of only checking one generic exception.

| Test Group | Scenario | Expected Result |
| --- | --- | --- |
| Configuration | Missing model or invalid timeout. | Application fails fast or validation clearly reports the property. |
| Authentication | Provider returns 401/403. | Classified as provider auth, no retry, and no misleading 401 returned to caller. |
| Connection | DNS/connect reset or timeout. | Classified as connection/timeout and retried per policy. |
| Rate limit | Provider returns 429 and `Retry-After`. | Waits per policy, caps attempts. |
| Provider unavailable | Provider returns 5xx. | Circuit breaker triggers and fallback executes if permitted. |
| Model/request | Wrong model ID or unsupported option. | No retry; reports configuration/request error. |
| Conversion | Malformed JSON, missing field, or unknown enum. | Reports output conversion failure and does not use invalid object. |
| Empty response | No generation or empty text. | Handled per contract, not assumed successful. |
| Streaming | Error after partial chunks or client cancel. | Event/termination follows contract, resources cleaned up. |
| Security | Exception contains secret or raw prompt. | Logs and HTTP body do not leak data. |

Unit tests can mock the adapter or gateway to produce each error type. Integration tests verify how the provider adapter maps real responses. It is unnecessary to call a live provider for every error branch; use stubs or mock HTTP servers for known statuses and responses.

## 18. Unit Test Example for Retry Policy

You can test that only errors marked retryable are retried:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class AiServiceExceptionTest {

    @Test
    void distinguishesRetryableAndNonRetryableFailures() {
        AiServiceException timeout = new AiServiceException(
                AiFailureKind.TIMEOUT, true, "AI_TIMEOUT",
                "Provider response timeout", null);

        AiServiceException invalidModel = new AiServiceException(
                AiFailureKind.MODEL_NOT_FOUND, false, "AI_MODEL_NOT_FOUND",
                "Configured model is unavailable", null);

        assertTrue(timeout.isRetryable());
        assertFalse(invalidModel.isRetryable());
    }
}
```

This is a unit test for internal classification metadata. Additional tests for the translator are needed to prove each upstream exception/status maps to the right kind and retryability. If policies vary by provider or error code, keep those cases in a test matrix.

## 19. Investigating a Production Error

When a request fails, you can investigate in order:

1. Find the correlation ID and identify the timestamp and business endpoint.
2. Determine whether the request passed validation and routing.
3. Identify the actual provider/model and policy version.
4. Check whether the error occurred during connection, waiting for the provider, or response conversion.
5. Inspect the sanitized upstream status/error code and retry history.
6. Check the provider's circuit breaker, quota, and latency.
7. If it is a conversion error, inspect the schema/finish reason and a safe fixture.
8. Determine whether any side effects or partial outputs were already emitted.
9. Change configuration/policy only after reproducing and testing the error branch.

Do not ask users to resend sensitive data through support channels merely for investigation. Use request IDs, masked metadata, and reproduction samples without real data whenever possible.

## 20. Summary

Errors in Spring AI can stem from configuration, authentication, connection, rate limits, provider/model issues, requests, or output conversion. Classifying errors at the adapter into internal types helps the service select the right action and avoid coupling to a single provider's exceptions.

Retry only transient errors with backoff, jitter, attempt caps, and deadlines. Do not retry credential errors, missing models, or invalid requests. Fallbacks must preserve data policies and capabilities. Return safe HTTP errors, write structured logs without leaking secrets or prompts, and test each branch individually along with interrupted streaming scenarios.

## Self-Check Questions

1. Why should a provider 401 error not be returned as a 401 to the end user?
2. Distinguish connection errors, model/request errors, and output conversion errors.
3. Which errors should generally not be retried, and why?
4. When is falling back to another model unsafe?
5. Why does structured output that parses successfully still need business validation?
6. What changes when a streaming error occurs after the server has already sent the first chunk?
