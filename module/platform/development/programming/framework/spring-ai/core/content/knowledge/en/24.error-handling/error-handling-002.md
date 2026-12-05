# Distinguishing Retryable Errors from Errors Requiring Request Fixes

When a Spring Boot application calls a model through Spring AI, a request can fail due to network interruptions, provider overload, rate limit exhaustion, invalid API keys, unsupported parameters, or prompts exceeding limits. These errors do not share the same remedy. Retrying only helps when the root cause can resolve on its own; if the request or configuration is wrong, resending the same request typically repeats the failure while increasing latency and cost.

Spring AI provides two general exceptions to represent the transience of model access errors: `TransientAiException` and `NonTransientAiException`. However, actual retry behavior also depends on the integration, provider SDK, HTTP client, and application configuration. Therefore, you must classify errors at the right layer and consult the documentation for the provider you use.

This lesson belongs to the SPRING_AI_CORE module, focusing on integrating `ChatModel`, `ChatClient`, `Prompt`, and providers into Spring Boot applications, as well as error handling, testing, and observing non-deterministic outputs. API examples reference Spring AI 2.1.x.

## 1. Two Primary Error Categories

### 1.1. Retryable Errors (Transient)

A transient error is one where the same operation might succeed if retried after a delay without modifying the request. The cause typically lies in a temporary network or service state:

- Connection reset or temporarily unable to establish.
- Read timeout or gateway timeout.
- Provider returns HTTP 500, 502, 503, or 504.
- HTTP 429 due to temporary rate limiting, if quota recovers after waiting.
- Provider undergoing deployment, maintenance, or brief overload.

Transient does not guarantee that a retry will succeed. It only means retrying is reasonably justified after applying backoff and attempt caps.

### 1.2. Errors That Cannot Be Resolved by Resending the Same Request (Non-Transient)

Non-transient errors typically keep failing until the application fixes the input, permissions, configuration, or model selection:

- Empty or malformed prompt, or prompt violating input limits.
- Context exceeding the model's token limit.
- Parameter unsupported by the model or outside valid bounds.
- Invalid, expired, or under-privileged API key.
- Non-existent model name or model not enabled for the account.
- Request using a modality or response format unsupported by the endpoint.
- Structured output failing conversion due to invalid data.

Some errors require fixing the prompt; others require fixing configuration or access permissions. Neither should be retried infinitely with the same request.

## 2. Distinguishing Retrying from Fixing the Request

The following table helps choose an initial action. This is general guidance; the provider's status and error codes remain the final authority.

| Scenario | Common Classification | Appropriate Action |
|---|---|---|
| Connection reset, transient DNS, read timeout | Transient | Bounded retry with backoff |
| HTTP 500/502/503/504 | Usually transient | Retry within retry budget and deadline |
| HTTP 429 due to rate limit | Possibly transient | Respect `Retry-After`, throttle rate, and retry |
| HTTP 429 due to exhausted quota | Must wait for quota or change plan | Do not retry continuously; report quota/circuit state |
| HTTP 400 due to invalid JSON or parameter | Non-transient | Fix request or options |
| Context length exceeded | Non-transient for current request | Trim context, chunk documents, or choose a suitable model |
| HTTP 401/403 | Non-transient | Check API key, project, scope, and permissions |
| HTTP 404 model not found | Non-transient | Fix model name or model access permissions |
| HTTP 413 payload too large | Non-transient | Reduce file size or split request |
| HTTP 422 validation/policy | Usually non-transient | Fix content or handle refusal per policy |
| Response parsing failed | Usually not a network error | Check output converter/schema; fix prompt or format |

Do not rely solely on HTTP status. A provider might use 400 for many distinct errors or use 429 for both rate limits and quotas. Read the provider's error code and structured response body in the adapter, then map them to application error types.

## 3. Spring AI Exception Hierarchy

Spring AI provides two exceptions in the `org.springframework.ai.retry` package:

- `TransientAiException`: a model access error considered temporary; a subsequent call may succeed without changing the request.
- `NonTransientAiException`: a non-temporary model access error; retrying the same operation typically keeps failing until the root cause is fixed.

Import example:

```java
import org.springframework.ai.retry.NonTransientAiException;
import org.springframework.ai.retry.TransientAiException;
```

In integrations that use Spring AI's retry support, `ResponseErrorHandler` can convert HTTP errors into one of these two types. `RetryTemplate` retries `TransientAiException` and `ResourceAccessException` by default; `ResourceAccessException` typically represents I/O errors such as connection refused or read timeout. `NonTransientAiException` is not retried by this policy.

Not every provider goes through the same `RetryTemplate`. Some integrations use their own SDK retries. For example, the OpenAI Java SDK has `spring.ai.openai.max-retries`; Anthropic and Amazon Bedrock also have retry mechanisms from their respective SDKs. Always check the documentation of the specific integration instead of assuming `spring.ai.retry` controls every provider.

## 4. Classifying HTTP Errors and Provider Codes

HTTP status is the first layer of signals. Error codes, structured messages, and request context help pinpoint the root cause more accurately.

| HTTP status | Example Causes | Suggested Decision |
|---:|---|---|
| 400 | Invalid prompt/options, malformed JSON, context too long | Fix request; do not retry as-is |
| 401 | Invalid or missing API key | Fix secret/credential |
| 403 | No permission to access model/project | Fix permissions or permitted model |
| 404 | Model or endpoint does not exist | Fix model name/URL |
| 408 | Server-side request timeout | May retry if deadline remains and operation is safe |
| 409 | State or request conflict | Read error code; may require state synchronization |
| 413 | Payload too large | Reduce size or split input |
| 422 | Unprocessable entity or rejected by policy | Fix content or route to policy branch |
| 429 | Rate limit or quota | Respect `Retry-After`; check whether quota can recover |
| 500 | Provider internal error | Bounded retry |
| 502/503/504 | Gateway/provider unavailable | Retry with backoff and deadline |

These statuses are not a fixed contract across all providers. For example, a policy refusal might be returned in the response body or via exceptions with different statuses. The adapter must inspect the specific error code rather than inferring a refusal solely from 400 or 422.

### 4.1. Retaining Useful Error Information

When catching exceptions, preserve:

- The provider and model called.
- HTTP status and provider error code if available.
- Application request ID and provider request ID if available.
- Normalized error group: transient, invalid request, authentication, quota, policy, or unknown.
- Timestamp, attempt count, and wait duration.

Do not log API keys, Authorization headers, full prompts, or sensitive data. Exception messages may contain part of the request or provider data; sanitize them before logging.

## 5. Spring AI Retry Configuration

For integrations using Spring AI's retry support, you can configure the `spring.ai.retry` property group. Example limiting to three retries and shortening backoff:

```yaml
spring:
  ai:
    retry:
      max-attempts: 3
      backoff:
        initial-interval: 1s
        multiplier: 2
        max-interval: 8s
      on-client-errors: false
```

In Spring AI's configuration, `max-attempts` is described as the number of retry attempts after the initial call for this retry mechanism. Thus, a value of 3 can produce up to four total calls: one initial call and three retries. Check the exact version's documentation to avoid confusing total attempts with retry count.

Common properties:

| Property | Meaning |
|---|---|
| `spring.ai.retry.max-attempts` | Maximum retry attempts after the initial call |
| `spring.ai.retry.backoff.initial-interval` | Initial wait interval |
| `spring.ai.retry.backoff.multiplier` | Exponential backoff multiplier |
| `spring.ai.retry.backoff.max-interval` | Maximum wait interval cap |
| `spring.ai.retry.on-client-errors` | Whether to treat HTTP 4xx errors as transient for retry |
| `spring.ai.retry.on-http-codes` | List of HTTP status codes to retry |
| `spring.ai.retry.exclude-on-http-codes` | List of HTTP status codes excluded from retry |

`on-client-errors` defaults to false in the retry configuration documented by Spring AI. Do not set it to true broadly because many 4xx errors require fixing the request or credentials. If a specific status must be retried, configure an explicit allowlist with `on-http-codes` and exclude non-retryable errors with `exclude-on-http-codes`, after verifying the provider contract.

### 5.1. Provider SDK-Specific Retries

Some integrations do not use the `spring.ai.retry` properties for their requests:

| Integration | Retry Mechanism |
|---|---|
| OpenAI | OpenAI Java SDK; `spring.ai.openai.max-retries` defaults to 3 per integration docs |
| Anthropic | Anthropic Java SDK; configure retries via integration/SDK properties |
| Amazon Bedrock | AWS SDK retry strategy |
| Other integrations | May use Spring AI `RetryTemplate` or a custom mechanism |

When both the SDK and the application have retries enabled, total requests can exceed expectations. For example, if the SDK retries three times and the outer layer also retries three times, the number of requests the provider receives can multiply across the two layers. Configure retry at only one layer if possible; if multiple layers must be used, calculate the total attempt budget.

## 6. Exponential Backoff and Jitter

Resending requests immediately can hit an overloaded provider with a burst of concurrent requests. Exponential backoff increases the wait duration after each failure:

\[
d_n = \min(d_{max}, d_0 \times m^{n-1})
\]

Where:

- `d0`: initial wait duration.
- `m`: multiplier.
- `dmax`: maximum wait interval.
- `n`: retry attempt number.

For example, with 1 second, multiplier 2, and a cap of 8 seconds: wait intervals are 1, 2, 4, and 8 seconds respectively.

**Jitter** adds small randomness to the wait interval so multiple instances do not retry at the exact same moment. A simple approach picks a random value between 0 and the computed backoff. If your current retry library does not support jitter, you can add it in the application's resilience layer.

If the provider returns `Retry-After`, honor that value per the HTTP/provider contract while ensuring it does not exceed the request or job deadline.

## 7. Retry Budget, Timeouts, and Circuit Breakers

Retries must be bounded by the total time the application is willing to wait. If each call has a 30-second timeout and the application retries multiple times, a single HTTP request can drag on for minutes.

Your design should include:

- Timeouts for connection and response.
- Maximum retry attempts.
- Maximum backoff and jitter.
- Overall deadline for the use case.
- Circuit breaker to temporarily pause calling a consistently failing provider.
- Bulkhead or concurrency limits to avoid exhausting threads/connections.
- Fallback or pending state if business logic permits.

A circuit breaker is not a retry. Retry re-attempts an operation; a circuit breaker stops calling a service deemed unhealthy for a period, then lets a few probe requests through.

If there is a background processing queue, persist the job state and next attempt timestamp instead of holding an HTTP connection open throughout backoff.

## 8. When Should You Fix the Request?

Non-transient errors require a concrete change before the next call. Common fixes:

| Error | Required Change |
|---|---|
| Context too long | Trim, chunk documents, pre-summarize, or pick a larger context window |
| Model does not support option | Remove option or pick a model with matching capabilities |
| Invalid temperature/top-p | Use values within the model's permitted range |
| Invalid JSON schema | Fix schema, data types, or converter |
| Unsupported input media | Switch to a modality-capable model/provider or convert format |
| API key/permission error | Fix secret, project, organization, or model permissions |
| Model does not exist | Choose a model name matching the endpoint and account |
| Prompt rejected by policy | Review intent and content against policy; do not retry to evade refusal |

### 8.1. Do Not Fix Requests by Arbitrarily Deleting Content

When a prompt is rejected, do not automatically strip sensitive keywords or rewrite the request to bypass safety filters. Distinguish invalid content from legitimate content falsely flagged. If the user can edit it, return an appropriate message and let them adjust it intentionally.

For an overly long context, trim only irrelevant portions and keep essential facts. Do not randomly truncate the start or end of a document if doing so risks losing critical conditions, warnings, or context.

## 9. Handling Exceptions at the Service Boundary

The application service or adapter should map Spring AI/provider exceptions to application errors. Example:

```java
import org.springframework.ai.retry.NonTransientAiException;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.stereotype.Component;

@Component
public class AiCallAdapter {

    private final ChatModel chatModel;

    public AiCallAdapter(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public ChatResponse call(Prompt prompt) {
        try {
            return chatModel.call(prompt);
        }
        catch (TransientAiException ex) {
            throw new AiProviderTemporarilyUnavailableException(
                "AI provider is temporarily unavailable", ex);
        }
        catch (NonTransientAiException ex) {
            throw new AiRequestRejectedException(
                "AI provider rejected the request", ex);
        }
    }
}
```

`AiProviderTemporarilyUnavailableException` and `AiRequestRejectedException` are application-defined exceptions. This example illustrates general classification; real implementations must handle SDK/provider exceptions as well as other failures like empty responses, HTTP client timeouts, or conversion errors.

Do not catch every `RuntimeException` and convert it to transient. If the cause is unknown, keep it in the `UNKNOWN` group and record the cause for investigation. Retrying a programming bug like `NullPointerException` only masks bugs.

### 9.1. Error Contract for HTTP APIs

Controllers should return stable application error codes rather than exception classes or internal provider messages:

| Internal Error | Suggested HTTP Status | Public Error Code |
|---|---:|---|
| Invalid input DTO | 400 | `VALIDATION_FAILED` |
| Invalid context/model option | 422 | `AI_REQUEST_INVALID` |
| Credential/configuration error | 500 or 503 depending on system responsibility | `AI_CONFIGURATION_ERROR` |
| Provider temporarily unavailable | 503 | `AI_PROVIDER_UNAVAILABLE` |
| Application rate limit | 429 | `REQUEST_RATE_LIMITED` |
| Provider quota exhausted | 503 or dedicated domain status | `AI_PROVIDER_QUOTA_EXCEEDED` |
| Empty/unconvertible output | 502 | `AI_INVALID_RESPONSE` |
| Content rejected by policy | 422 or suitable domain status | `CONTENT_REJECTED` |

These are suggested API conventions. Distinguish application user quota from credential/provider quota. Those two situations may require different HTTP statuses and remediation guidance.

## 10. Retries and Idempotency

A model call typically produces a new result and may incur cost. If the client times out, the application does not know for sure whether the provider finished processing. Retrying can generate another result and another charge.

For use cases with side effects, the risk is higher:

- The model requests sending an email or creating a ticket via a tool.
- An agent invokes a data-mutating tool, then the request times out before receiving the response.
- A job is reprocessed by a worker after a previous worker partially completed it.

Mitigations:

- Generate a stable application request ID or job ID.
- Use an idempotency key for internal APIs with side effects when supported.
- Persist step-by-step state and tool execution results.
- Check state before re-executing an action.
- Separate content generation steps from side-effect execution steps.
- Do not retry an entire agent loop without knowing whether tools have already run.

Retrying a model call may be acceptable if it only generates text; retrying a payment transaction or record update without idempotency can have severe consequences.

## 11. Streaming Has Its Own Retry Constraints

Retrying streaming is more complex than synchronous calls. When a `Flux` has emitted partial content and then errors, resubscribing can trigger a new model call and stream from the beginning. The client might receive duplicate content or two different answers concatenated together.

Principles:

- Before emitting the first chunk, retry may be considered if the publisher/provider allows it and no side effects occurred.
- After content has been emitted, do not auto-retry and append new output onto the old stream.
- If a retry is needed, terminate the current stream with an error event and create a new request/job with its own ID.
- Do not assume the provider's retry policy applies to streaming; some integrations only apply it to synchronous APIs.
- When a client cancels a stream, distinguish cancellation from provider failure; cancellation is not a reason to automatically resend.

For SSE, the event contract should include `requestId`, `delta`, `complete`, and `error`. Do not emit `complete` if the stream terminated due to an error.

## 12. Structured Output: Schema Errors Are Not Network Errors

If the model returns malformed JSON, wrong types, or missing fields, network retries will not fix the root cause. This is an output/conversion error and requires a separate mechanism:

1. Verify the JSON Schema and target Java type.
2. Use provider-native structured output when supported by the model.
3. Use `validateSchema()` or a validation advisor if appropriate so the model repairs output based on schema errors.
4. Run Bean Validation and business validation after deserialization.
5. If it still fails, return a controlled output error or route for review.

`validateSchema()` may trigger additional model calls to repair output, but that is a self-correction retry, distinct from network error retries. Cap the attempt count and account for token/cost separately. Do not use network retries to mask schema errors.

## 13. Provider Fallback and Configuration Fixes

Falling back to another provider can help when the primary provider is temporarily unavailable, but should not be used to bypass request errors or policy refusals.

Before falling back, verify:

- The backup provider supports the same required modalities and capabilities.
- Prompts, model options, and structured output map equivalently.
- Data is permitted to be sent to the backup provider under security policies.
- Backup provider's quota, latency, and cost.
- The primary provider's error category is genuinely a recoverable outage/rate limit.

Do not automatically fall back when the API key is wrong, the model lacks permission, the schema is invalid, or content is refused. Those cases require fixing configuration/requests or handling per policy.

## 14. Testing Retry Strategies

Use mocks/fakes to verify call counts and error mapping without calling real models for every scenario.

| Scenario | Expected Result |
|---|---|
| First attempt transient, second succeeds | Returns success and accurate attempt count |
| Repeated transient exceeding budget | Stops after limit, returns temporary provider error |
| Non-transient | Does not retry the same request |
| 401/403 | Does not retry; reports configuration/permission error |
| 429 with `Retry-After` | Waits per policy without exceeding deadline |
| 429 quota exhausted | Does not retry continuously; marks quota exhausted |
| Timeout after provider may have processed | Avoids duplicate side effects; checks idempotency |
| Stream fails after partial deltas | Does not append retry output to old stream |
| Invalid JSON/schema | Enters validation/self-correction path, not network retry |
| Both SDK and outer layer have retry | Verifies actual total call count does not exceed budget |

Unit test example for an exception-classifying service:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.retry.NonTransientAiException;

class AiCallAdapterTest {

    @Test
    void doesNotConvertInvalidRequestIntoRetryableError() {
        ChatModel model = mock(ChatModel.class);
        when(model.call(org.mockito.ArgumentMatchers.any(Prompt.class)))
            .thenThrow(new NonTransientAiException("Invalid request"));

        AiCallAdapter adapter = new AiCallAdapter(model);

        assertThrows(AiRequestRejectedException.class,
            () -> adapter.call(new Prompt("test")));
    }
}
```

The test above verifies mapping at the adapter. Tests for the retry template should check attempt counts and wait intervals using a fake clock/scheduler or short test-specific policies, avoiding long delays in unit tests.

### 14.1. Testing Against a Real Provider

Selective integration tests should verify:

- API key and model have working permissions.
- Provider returns error codes as documented.
- Timeouts and rate limits map properly.
- Unsupported model options are handled as request errors.
- Provider SDK retries and Spring AI retries do not multiply unexpectedly.

Do not generate heavy load to test rate limits on production accounts. Use a test environment, mock server, or provider sandbox if available.

## 15. Observability and Operations

To understand whether retries are helping or hurting the system, track:

- Initial call count and retry count by provider/model.
- Ratio of transient/non-transient/unknown errors.
- HTTP status and provider error codes.
- Backoff duration, timeout, and total latency.
- Requests blocked by the circuit breaker.
- Success rate after retry.
- Token usage and costs incurred by repeated calls.
- Output/schema error count separate from connection errors.

Metrics should use low-cardinality labels such as provider, model family, error category, and operation. Do not use prompt, user ID, or request ID as metric labels. Request IDs belong in controlled traces/logs instead.

If the post-retry success rate is low, review error classification and the provider. If most retries end in 400/401/403, the retry policy is too broad or the adapter is misclassifying errors.

## 16. Common Pitfalls

| Symptom | Cause | Remedy |
|---|---|---|
| Bad requests keep getting resent | Treating every exception as transient | Only retry allowlisted exceptions/statuses |
| Persistent 429 | Not reading `Retry-After` or quota exhausted | Wait per header, reduce concurrency, or handle quota |
| Repeated 401/403 | Invalid credentials/permissions | Stop retrying and fix configuration |
| Total requests higher than configured | Both SDK and application layer retry | Calculate end-to-end attempt budget and keep one retry layer if possible |
| Requests take too long | Multiple retries plus timeouts and backoff | Set an overall deadline and cap attempts |
| Client receives duplicate text in stream | Resubscribing after deltas were emitted | Do not retry and append to old stream; create a new request |
| Costs spike after timeouts | Provider processed request, client missed response | Use job ID/idempotency and track state |
| Malformed JSON undergoes network retry | Confusing conversion errors with transport errors | Use separate schema validation/self-correction |
| Fallback triggers on bad requests | Not distinguishing outages from permanent errors | Only fall back for identified transient provider errors |

## 17. Knowledge Self-Check

1. Distinguish `TransientAiException` and `NonTransientAiException`.
2. Why can HTTP 429 represent either a temporary rate limit or an exhausted quota?
3. Why should you not retry all 4xx errors?
4. Which integrations can use Spring AI's retry, and which use SDK-provided retries?
5. Is `spring.ai.retry.max-attempts` counted as the number of retries or total calls in the documented retry mechanism?
6. How do exponential backoff and jitter help reduce load on a provider?
7. Why are a retry budget and an overall deadline necessary?
8. Distinguish network error retries from structured output self-correction retries.
9. Why can retrying streaming after emitting deltas cause the client to receive duplicate content?
10. What conditions must be checked before falling back to another provider?

## Conclusion

Retry is only appropriate when an error can recover on its own. `TransientAiException` and I/O errors are signals to consider retrying; `NonTransientAiException` usually requires fixing the request or configuration. However, each integration may use a different retry mechanism, so classify based on exceptions, HTTP status, and provider error codes. Use backoff, jitter, `Retry-After`, retry budgets, and deadlines to control load; check idempotency to avoid duplicate side effects or costs; separate structured output errors and policy refusals from network errors. When a request is wrong, fix the cause before calling again.

## References

- [Spring AI 2.1.x – Retry guide](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/resilience/retry.html)
- [Spring AI API – TransientAiException](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/retry/TransientAiException.html)
- [Spring AI API – NonTransientAiException](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/retry/NonTransientAiException.html)
- [Spring AI API – RetryUtils](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/retry/RetryUtils.html)
- [Spring AI 2.1.x – OpenAI Chat retry properties](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring Framework – REST client error handling](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)
