# Testing Timeouts, Retries, and Fallbacks

A Spring Boot application using Spring AI may work well when the provider responds normally, yet fail when the network slows down, the model is overloaded, rate limits appear, or a single call exceeds its deadline. Timeouts, retries, and fallbacks make the application more resilient, but only when they are configured deliberately and tested at the right boundaries.

This lesson focuses on testing three behaviors:

- **Timeout:** the application stops waiting when a single call or the entire use case exceeds its allowed duration.
- **Retry:** the application retries transient errors with bounded attempt counts and wait intervals.
- **Fallback:** the application switches to a backup option when the primary provider is unavailable and the use case permits it.

The examples use Spring AI 2.1.0, Java, JUnit 5, and Mockito. Some providers use Spring AI's retry support; others use retry logic built into their own SDKs. Always identify which integration is in use before writing tests for configuration.

## 1. Why Test Resilience?

A model call is a network call to an external service. Outcomes can be affected by:

- Time to establish a connection or receive a response.
- Provider overload, rate limiting, or maintenance.
- Unauthorized API keys, projects, or models.
- Oversized prompts/contexts or invalid options.
- The SDK retrying internally while the application also retries.
- A client cancelling a stream after the provider has already begun processing.
- The provider completing the request while the response is lost in transit.

Without testing these scenarios, the system can hold HTTP connections open too long, retry endlessly, inflate costs, duplicate operations, or return inconsistent errors.

## 2. Distinguishing Timeout Types

No single timeout covers every phase of a request:

| Timeout Type | Scope | Example Scenario |
|---|---|---|
| Connection timeout | Time to establish a connection to the provider | DNS, TCP, or TLS handshake fails to complete |
| Response/read timeout | Time waiting for the response or next data chunk | Provider receives the request but responds too slowly |
| Request timeout | Maximum duration for one call in the client/provider SDK | A single generation exceeds the configured limit |
| Queue/admission timeout | Time waiting for a concurrency slot or queue entry | All concurrency permits are exhausted |
| Overall deadline | Total time for the entire use case, including queuing, attempts, and backoff | Multiple retries cause the request to drag on too long |
| Stream idle timeout | Maximum interval without receiving a new chunk | A stream stalls between two chunks |

A provider client timeout usually limits only a single HTTP/SDK request. It does not necessarily include queue wait time, retries, and backoff. The application needs an overall deadline aligned with its API SLA.

For example, if an API has a 20-second deadline, you cannot configure three provider calls of 15 seconds each and expect the request to always finish within 20 seconds. The total time budget must account for all attempts plus the waits between them.

## 3. Provider-Specific Timeout and Retry Configuration

Spring AI integrations do not all use the same retry mechanism. Some use Spring AI's `RetryTemplate`; others use retries built into the provider's official SDK.

### 3.1. OpenAI Configuration Example

The OpenAI integration uses the OpenAI Java SDK. You can configure request timeout and retry count:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      timeout: 10s
      max-retries: 1
```

`spring.ai.openai.timeout` bounds request duration in the OpenAI client; `spring.ai.openai.max-retries` controls SDK retries. Per the Spring AI 2.1.0 documentation, the documented defaults for OpenAI are a 60-second timeout and up to 3 retries. Model-specific properties can override global configuration when supported by the integration.

Do not assume `spring.ai.retry.*` controls retries for every provider. Spring AI's Retry documentation distinguishes OpenAI/Anthropic/Amazon Bedrock—which use SDK retries—from integrations that use Spring AI's retry support.

### 3.2. Configuration Example for Integrations Using Spring AI RetryTemplate

For integrations documented as using `spring.ai.retry`, set a smaller retry budget than the default in test environments:

```yaml
spring:
  ai:
    retry:
      max-attempts: 2
      backoff:
        initial-interval: 100ms
        multiplier: 2
        max-interval: 500ms
      on-client-errors: false
```

`max-attempts` in this retry support represents the number of retries after the initial call. A value of `2` can produce up to three total calls. The documented default in Spring AI 2.1.x is 10 retries (up to 11 total calls); avoid leaving such a high default active in fast tests.

Spring AI's retry support retries `TransientAiException` and `ResourceAccessException`. `NonTransientAiException` is not retried by this mechanism. The list of supported integrations and HTTP status mappings varies by provider; check the corresponding provider documentation before applying configuration.

### 3.3. Recording the Configuration Under Test

A resilience test should establish:

- Which provider/model is being called.
- What the SDK/client-layer timeout is.
- Whether retries are handled by Spring AI or the SDK.
- Maximum retry count and backoff parameters.
- The overall use-case deadline.
- Whether a circuit breaker or fallback is active.

If you do not know which layer is retrying, the actual number of requests may exceed the budget the test is checking.

## 4. Decoupling the Provider from Business Logic for Testability

An application service should depend on a small application-defined interface. For example:

```java
public interface AnswerProvider {
    String generate(String prompt);
}
```

The Spring AI adapter implements this interface using `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Component;

@Component
public class SpringAiAnswerProvider implements AnswerProvider {

    private final ChatClient chatClient;

    public SpringAiAnswerProvider(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @Override
    public String generate(String prompt) {
        return chatClient.prompt()
            .user(prompt)
            .call()
            .content();
    }
}
```

Unit tests for retry/fallback can use a fake `AnswerProvider` without starting the Spring context or calling a real model. The adapter still needs dedicated integration tests to verify timeouts, HTTP mapping, and SDK configuration.

## 5. Testing Timeouts at the Application Boundary

Unit tests can use a fake provider with controlled response timing to test the application service's deadline. The example below tests a wrapper using `Future.get(timeout, unit)`; it does not replace HTTP client timeout testing:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class DeadlineAnswerService implements AutoCloseable {

    private final AnswerProvider provider;
    private final ExecutorService executor = Executors.newCachedThreadPool();

    public DeadlineAnswerService(AnswerProvider provider) {
        this.provider = provider;
    }

    public String generate(String prompt, long timeoutMillis) {
        Future<String> future = executor.submit(
            () -> provider.generate(prompt));
        try {
            return future.get(timeoutMillis, TimeUnit.MILLISECONDS);
        }
        catch (TimeoutException ex) {
            future.cancel(true);
            throw new AiDeadlineExceededException(
                "AI request exceeded deadline", ex);
        }
        catch (InterruptedException ex) {
            future.cancel(true);
            Thread.currentThread().interrupt();
            throw new AiRequestInterruptedException(
                "AI request was interrupted", ex);
        }
        catch (java.util.concurrent.ExecutionException ex) {
            throw new AiProviderCallException(
                "AI provider call failed", ex.getCause());
        }
    }

    @Override
    public void close() {
        executor.shutdownNow();
    }
}
```

`AiDeadlineExceededException`, `AiRequestInterruptedException`, and `AiProviderCallException` are application-defined exceptions. This example illustrates an application-layer deadline; `cancel(true)` only sends an interrupt to the thread. It does not guarantee that the SDK or HTTP request actually stops if the implementation does not support cancellation. In production, prefer HTTP client/provider SDK timeouts and manage executors with an explicit lifecycle; never create a new executor per request.

### 5.1. Unit Testing Deadlines with a Fake Provider

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.concurrent.CountDownLatch;
import org.junit.jupiter.api.Test;

class DeadlineAnswerServiceTest {

    @Test
    void timesOutWhenProviderDoesNotReturnInTime() {
        AnswerProvider slowProvider = prompt -> {
            try {
                new CountDownLatch(1).await();
                return "never reached";
            }
            catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Fake provider interrupted", ex);
            }
        };

        try (DeadlineAnswerService service =
                new DeadlineAnswerService(slowProvider)) {
            assertThrows(AiDeadlineExceededException.class,
                () -> service.generate("test", 100));
        }
    }
}
```

In a complete test, close the executor after the test or inject a Spring-managed executor to avoid leaking background threads. The fake above waits for an interrupt so `future.cancel(true)` can terminate the task. A fake that ignores interrupts may continue running after the test times out; that is one reason to test cancellation behavior separately.

## 6. Testing Timeouts at the HTTP/Provider Client Layer

Testing at the application boundary does not prove that the provider SDK timeout is configured properly. You need an adapter integration test with a mock HTTP server capable of delaying responses.

You can use `MockWebServer` or WireMock:

1. Start the mock server on a dynamic port.
2. Point the provider base URL to the mock server.
3. Configure a short request timeout in the test profile.
4. Configure the mock server to delay the response longer than the timeout.
5. Invoke the real Spring AI adapter.
6. Verify the call fails due to timeout within the expected timeframe.
7. Check the actual request count to determine whether the SDK retried.

Slow-response example with OkHttp `MockWebServer`:

```java
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;

server.enqueue(new MockResponse()
    .setResponseCode(200)
    .setBody("{}")
    .setBodyDelay(2, TimeUnit.SECONDS));
```

In Spring tests, you can override the provider base URL via `@DynamicPropertySource` or a `ConnectionDetails` bean. Spring AI 2.1.0's OpenAI integration supports providing a custom `OpenAiConnectionDetails` bean, which is useful when testing with a mock server or an OpenAI-compatible model server.

Do not only assert that an exception was thrown. Verify that:

- The exception is mapped to a timeout/retryable failure properly.
- Total elapsed time does not excessively overshoot the test deadline.
- The HTTP request count matches the retry policy.
- No unintended fallback occurred.
- No secrets or sensitive prompts were written to logs.

Timeout tests should allow reasonable tolerance because CI runners have different latency characteristics than developer machines. Avoid razor-thin timeouts like 5 ms when the goal is to verify behavior on the scale of hundreds of milliseconds or seconds.

## 7. Testing Retries with a Fake Provider

Retry logic should be tested with deterministic outcomes, without relying on a model generating random content. A fake provider can fail a fixed number of times before succeeding:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.ai.retry.TransientAiException;

class FlakyAnswerProvider implements AnswerProvider {

    private final AtomicInteger calls = new AtomicInteger();
    private final int failuresBeforeSuccess;

    FlakyAnswerProvider(int failuresBeforeSuccess) {
        this.failuresBeforeSuccess = failuresBeforeSuccess;
    }

    @Override
    public String generate(String prompt) {
        int attempt = calls.incrementAndGet();
        if (attempt <= failuresBeforeSuccess) {
            throw new TransientAiException("Temporary provider failure");
        }
        return "generated answer";
    }

    int callCount() {
        return calls.get();
    }
}
```

The test can verify the invocation count:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.core.retry.RetryPolicy;
import org.springframework.core.retry.RetryTemplate;

class RetryBehaviorTest {

    @Test
    void succeedsAfterTwoTransientFailures() {
        FlakyAnswerProvider provider = new FlakyAnswerProvider(2);

        RetryPolicy policy = RetryPolicy.builder()
            .maxRetries(2)
            .includes(TransientAiException.class)
            .delay(Duration.ofMillis(10))
            .multiplier(1)
            .maxDelay(Duration.ofMillis(10))
            .build();
        RetryTemplate retryTemplate = new RetryTemplate(policy);

        String result = retryTemplate.invoke(() -> provider.generate("hello"));

        assertEquals("generated answer", result);
        assertEquals(3, provider.callCount());
    }
}
```

The test configures `RetryTemplate` with a short delay to run fast and verify invocation counts. In adapter tests, still verify that the model integration actually uses the right retry mechanism and corresponding properties.

### 7.1. Testing Spring Framework's RetryTemplate

Integrations using Spring AI's retry support rely on `org.springframework.core.retry.RetryTemplate`. You can test a policy with a template using a very short delay:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.core.retry.RetryPolicy;
import org.springframework.core.retry.RetryTemplate;

AtomicInteger calls = new AtomicInteger();

RetryPolicy policy = RetryPolicy.builder()
    .maxRetries(2)
    .includes(TransientAiException.class)
    .delay(Duration.ofMillis(10))
    .multiplier(1)
    .maxDelay(Duration.ofMillis(10))
    .build();

RetryTemplate retryTemplate = new RetryTemplate(policy);

String value = retryTemplate.invoke(() -> {
    if (calls.incrementAndGet() < 3) {
        throw new TransientAiException("temporary failure");
    }
    return "ok";
});
```

This snippet verifies a policy with two retries after the initial attempt, succeeding on the third call. It tests `RetryTemplate` directly; separate adapter tests are still needed to prove the integration wires this exact template.

### 7.2. Verifying Errors That Must Not Be Retried

Errors that cannot be resolved by resending the exact same request must not increase the invocation count:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import org.springframework.ai.retry.NonTransientAiException;

AtomicInteger calls = new AtomicInteger();

assertThrows(NonTransientAiException.class, () ->
    retryTemplate.invoke(() -> {
        calls.incrementAndGet();
        throw new NonTransientAiException("invalid request");
    })
);

assertEquals(1, calls.get());
```

This test ensures non-transient errors are not retried by the configured policy. Also test invalid API keys, nonexistent models, invalid requests, and policy refusals according to each provider's specific mapping.

## 8. Testing HTTP 429, 5xx, and Retry-After

Use a mock HTTP server to control the response sequence. For example:

| Attempt | Response | Expected Outcome |
|---:|---|---|
| 1 | 503 Service Unavailable | Retried if provider mapping treats it as transient |
| 2 | 503 Service Unavailable | Retried within budget |
| 3 | 200 with valid response | Returns successful result |
| 1 | 401 Unauthorized | Stops, no retry |
| 1 | 400 Invalid Request | Stops, requires fixing request |
| 1 | 429 + `Retry-After` | Waits per policy if rate limit is recoverable |
| 1 | 429 quota exhausted | Does not retry continuously; transitions to quota error state |

Providers may reuse the same HTTP status for different root causes. Tests should set accurate error bodies/provider error codes, not just status codes.

When testing `Retry-After`, record the timestamp of the next request and verify that the application does not send it earlier than requested by the provider. Avoid long `Thread.sleep` calls in unit tests; use a fake clock/scheduler or a mock server with a short interval.

## 9. Testing Fallbacks

A fallback is a backup provider or result used when the primary provider cannot serve the request. A safe policy usually falls back only on classified transient failures, not on every exception.

Example application service with two providers:

```java
import org.springframework.stereotype.Service;

@Service
public class FallbackAnswerService {

    private final AnswerProvider primary;
    private final AnswerProvider secondary;

    public FallbackAnswerService(
            @org.springframework.beans.factory.annotation.Qualifier("primaryAnswerProvider")
            AnswerProvider primary,
            @org.springframework.beans.factory.annotation.Qualifier("secondaryAnswerProvider")
            AnswerProvider secondary) {
        this.primary = primary;
        this.secondary = secondary;
    }

    public String answer(String prompt) {
        try {
            return primary.generate(prompt);
        }
        catch (AiProviderUnavailableException ex) {
            return secondary.generate(prompt);
        }
    }
}
```

`AiProviderUnavailableException` is an application-defined domain exception. The adapter translates `TransientAiException` or the corresponding SDK transient error into this exception; permanent errors are mapped to a different exception. For example:

```java
public class AiProviderUnavailableException extends RuntimeException {
    public AiProviderUnavailableException(String message) {
        super(message);
    }

    public AiProviderUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
public class AiRequestRejectedException extends RuntimeException {
    public AiRequestRejectedException(String message) {
        super(message);
    }
}
```

Both qualifiers `primaryAnswerProvider` and `secondaryAnswerProvider` must match bean names registered in the application. You can use `@Bean("primaryAnswerProvider")` and `@Bean("secondaryAnswerProvider")`, or adjust the `@Qualifier` values to match actual bean names.

Do not automatically fall back for:

- `NonTransientAiException` caused by invalid requests or unsupported models.
- Invalid API keys, missing permissions, or disabled models.
- Moderation/content refusals.
- Structured output schema errors or business validation failures.
- Unclassified programming bugs.

If the primary provider already received the request before the response timed out, falling back may trigger an extra text/image generation and incur additional cost. For operations with side effects, do not fall back when execution status is unknown or idempotency is missing.

### 9.1. Unit Testing Successful Fallback

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import org.junit.jupiter.api.Test;
class FallbackAnswerServiceTest {

    @Test
    void usesSecondaryProviderAfterTransientPrimaryFailure() {
        AnswerProvider primary = mock(AnswerProvider.class);
        AnswerProvider secondary = mock(AnswerProvider.class);

        when(primary.generate("hello"))
            .thenThrow(new AiProviderUnavailableException("temporary outage", null));
        when(secondary.generate("hello"))
            .thenReturn("answer from secondary");

        var service = new FallbackAnswerService(primary, secondary);

        assertEquals("answer from secondary", service.answer("hello"));
        verify(primary).generate("hello");
        verify(secondary).generate("hello");
    }
}
```

### 9.2. Verifying Fallback Does Not Trigger on Permanent Failures

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import org.junit.jupiter.api.Test;

class FallbackAnswerServicePermanentFailureTest {

@Test
void doesNotFallbackForInvalidRequest() {
    AnswerProvider primary = mock(AnswerProvider.class);
    AnswerProvider secondary = mock(AnswerProvider.class);
    var service = new FallbackAnswerService(primary, secondary);

    when(primary.generate("bad prompt"))
        .thenThrow(new AiRequestRejectedException("invalid request"));

    assertThrows(AiRequestRejectedException.class,
        () -> service.answer("bad prompt"));

    verify(secondary, never()).generate("bad prompt");
}
}
```

The test suite should also verify what happens if the secondary provider also fails: the exception must map to an appropriate application error, the primary cause may be preserved as suppressed/cause or in traces, and the system must not create a recursive fallback loop.

## 10. Fallbacks Must Be Compatible in Capabilities and Data Policy

Two providers do not necessarily produce equivalent results. Before failing over to a backup provider, verify:

- Whether the backup model supports the required modality, context window, and output format.
- Whether structured output schemas, tool definitions, and options map accurately.
- Whether data is permitted to be sent to the backup provider under security/residency policies.
- Whether cost, latency, and quota of the backup provider fit within budget.
- Whether results must explicitly record which provider/model was used.

Never use fallback to bypass moderation refusals or safety policies. If the primary provider rejects content, the application must handle the refusal per policy rather than routing the prompt to another provider seeking a less restrictive outcome.

## 11. Circuit Breakers and Fallbacks Are Distinct Mechanisms

A circuit breaker tracks failures over a time window and temporarily stops calling a provider when the error rate exceeds a threshold. A fallback chooses an alternative action when the primary provider cannot serve the request.

| Mechanism | Goal | What to Test |
|---|---|---|
| Timeout | Limit waiting time | Slow requests stop/fail per deadline |
| Retry | Retry recoverable errors | Attempt count, backoff, and exception types |
| Circuit breaker | Stop calling a consistently failing provider | Transitions between `OPEN`, `HALF_OPEN`, and `CLOSED` per policy |
| Fallback | Use backup provider or backup result | Runs only for eligible errors and never loops infinitely |

Do not place lengthy retries inside a circuit breaker without accounting for total elapsed time. Nor does a circuit breaker by itself make fallback safe; the application must decide which error types are permitted to fail over.

## 12. Testing Streaming Timeouts and Cancellation

Streaming has a longer lifecycle than a synchronous response. Verify:

- Missing first chunk before the allowed deadline.
- Silence between two chunks exceeding the stream idle timeout.
- Provider closing the connection mid-stream.
- Client cancelling the subscription.
- Retries not re-emitting already-delivered content.
- Permits/connections released on complete, error, or cancel.

If a stream has already emitted partial content and then errors, do not automatically retry and append new output onto the old stream. The client could receive duplicated content or two conflicting answers. Terminate the stream with an error event carrying a stable code; if the user wants to try again, start a new request with a new request ID.

A Reactor test can use `StepVerifier` to assert events, errors, and cancellation. Use `VirtualTimeScheduler` when testing Reactor timeout/backoff operators to avoid waiting in real time; however, HTTP SDK timeouts still require a mock server or integration test.

## 13. Testing Idempotency and Duplicate Costs

A timeout does not prove the provider never processed the request. The provider may have generated a response that never reached the client. On retry or fallback, the system can generate extra output and incur duplicate costs.

For operations with side effects or expensive jobs, test:

- Whether a duplicate `requestId` is detected.
- Whether an already-completed job is re-sent when a worker restarts.
- Whether tool calls or transactions are executed twice.
- Whether fallback generates extra output after the primary provider already completed.
- Whether job state reflects `PENDING`, `COMPLETED`, `FAILED`, or `UNKNOWN` when a response is lost.

Use an idempotency key or a job-status table with a unique key. Do not rely solely on detecting identical prompt text; two requests with identical content can still be two independent user requests.

## 14. Minimum Testing Matrix

| Scenario | Expected Behavior |
|---|---|
| Provider responds fast | Returns result within deadline |
| Provider responds slower than request timeout | Call fails per configured timeout |
| Provider responds slowly but within deadline | Call completes normally |
| Transient error then success | Retries expected number of times, returns result |
| Transient error exhausts retry budget | Stops and returns provider-unavailable error |
| Non-transient error | Does not retry |
| HTTP 429 with `Retry-After` | Waits per policy or returns throttled if deadline is insufficient |
| HTTP 401/403 | Does not retry and does not fall back as an outage |
| Primary provider timeout | Falls back only if policy permits |
| Primary provider refusal | Does not fall back to evade policy |
| Backup provider also fails | Returns final error with clear cause/trace |
| Circuit breaker `OPEN` | Skips calling primary provider; applies fallback or rejects per policy |
| Stream cancelled | Releases resources and does not auto-retry |
| Timeout after provider processed request | Does not trigger duplicate side effects/jobs |
| App retry and SDK retry both enabled | Total HTTP requests stay within expected budget |

## 15. Distinguishing Resilience Testing from Content Quality

Timeout/retry/fallback tests verify operational behavior: invocation counts, wait durations, error states, and provider selection. They do not prove that the model's answers are accurate or helpful.

For content evaluation, Spring AI provides `Evaluator`, `RelevancyEvaluator`, and `FactCheckingEvaluator`. You can use them in integration tests for RAG or document-grounded answers. An evaluator is itself a model call and may be non-deterministic; do not use it to replace deterministic tests for timeouts or retries.

A complete test suite should separate:

- Unit tests with fake providers for policies and control flow.
- Adapter tests with a mock HTTP server for timeouts, status codes, and actual retries.
- Integration tests with a real provider in a quota-isolated environment.
- Evaluation tests for answer quality and grounding.

## 16. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Test times out, yet request keeps running in background | Cancelling `Future` cannot stop the SDK/client | Test real cancellation and HTTP timeout configuration |
| Retry tests take too long | Using production backoff in unit tests | Inject short policies or a fake clock/scheduler |
| More requests sent than expected | Both SDK and application layer are retrying | Audit attempt budgets across every layer |
| Fallback triggers on bad requests | Catching all `RuntimeException`s | Fall back only on classified transient exceptions |
| Fallback sends data to an out-of-policy provider | Missing data residency/consent check | Verify provider capabilities and data policy before failover |
| Tests pass, yet production still times out | Only mocked the provider without testing HTTP client | Add slow-response tests with a mock server |
| Client receives duplicated answers in stream | Retried after chunks were already emitted | Terminate stream with error and start a new request |
| Costs spike after timeouts | Provider processed request before client timed out | Use idempotency/job state and track request IDs |
| Model tests require exact text | Output is non-deterministic | Assert structure, criteria, and status instead of exact match |

## 17. Knowledge Self-Check

1. Distinguish connection timeout, response timeout, and overall deadline.
2. Why does a provider SDK timeout not necessarily include retry and queue wait times?
3. How is `spring.ai.retry.max-attempts` counted in Spring AI's retry support?
4. Which provider integrations have their own SDK-level retries?
5. Why should a fake provider be used to test retry counts?
6. When is a mock HTTP server needed instead of mocking `ChatModel`?
7. Why should you not fall back on invalid requests or moderation refusals?
8. How does a circuit breaker differ from retries and fallbacks?
9. Why can a timeout lead to duplicate output generation or duplicate side effects?
10. How do you test stream cancellation without waiting in real time?
11. How do resilience tests differ from content quality evaluation tests?

## Conclusion

Timeouts, retries, and fallbacks must be tested at both the application layer and the provider client layer. Use fake providers to verify policies and call counts; use a mock HTTP server to verify timeouts, status codes, and real adapter retries; and use quota-isolated integration tests to verify provider configuration. Only retry transient errors, and only fall back when the primary provider is unavailable and the backup meets both capability and data policies. Enforce an overall deadline, avoid stacked retries across layers, check idempotency, and never stitch a stream back together after partial content has been emitted.

## References

- [Spring AI 2.1.x – Retry](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/resilience/retry.html)
- [Spring AI 2.1.0 – OpenAI Chat Properties](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI 2.1.0 – Anthropic Chat Properties](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html)
- [Spring AI 2.1.0 – Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring Framework 7 – Resilience Features](https://docs.spring.io/spring-framework/reference/core/resilience.html)
- [OkHttp MockWebServer](https://square.github.io/okhttp/5.x/mockwebserver/okhttp3.mockwebserver/)
