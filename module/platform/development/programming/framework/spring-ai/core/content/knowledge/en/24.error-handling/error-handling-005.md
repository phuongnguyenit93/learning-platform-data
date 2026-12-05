# Retries, Exponential Backoff, and Attempt Limits

When a Spring AI application calls a model or provider, some errors are short-lived: rate limits, overloaded gateways, reset connections, or request timeouts. Retries allow the application to re-attempt operations likely to succeed after a wait. However, retrying every error or retrying continuously can inflate model costs, amplify incidents, and produce duplicate side effects.

A good retry policy must answer four questions: which errors may be retried, how long to wait before the next attempt, how many total attempts are allowed, and when to stop because time ran out or the caller canceled the request. With Spring AI integrations, you must also account for billable model calls, non-deterministic outputs, and streaming responses that may have already emitted partial content before failing.

## 1. Why Controlled Retries Matter

A request to a provider can fail for many reasons:

- Temporary network drop or connection closed mid-flight.
- Provider returns HTTP 429 due to exceeding rate limits.
- Provider or gateway returns HTTP 5xx while overloaded.
- Request timeout because the model takes too long to process.
- Temporary DNS, TLS, or connection pool failures.
- Supporting services like a vector store or tool backend are temporarily unavailable.

Retries help when the error can resolve on its own after some time. If the error stems from an invalid API key, non-existent model, context limit violation, or invalid parameter, resending the same request will usually keep failing. Those errors require fixing configuration or input data.

Retries are not free either. A model call can consume tokens and incur charges even if the application never receives the final result. If multiple instances retry immediately at once, they can pile extra load onto an already overloaded provider.

## 2. Classifying Errors Before Retrying

Do not enable retries for every Exception. Normalize errors from Spring AI/providers into categories the application understands:

| Error Group | Examples | Should Retry? |
|---|---|---|
| Temporary network error | Connection reset, connect timeout, transient DNS failure | Usually yes, if request is still within deadline |
| Rate limit | HTTP 429, short-term quota | Yes, honoring Retry-After or backoff |
| Provider overload | HTTP 500, 502, 503, 504 | Usually yes, with a capped number of attempts |
| Request timeout | Provider takes longer than allowed | Possibly, if operation is safe and time budget remains |
| Authentication/authorization | HTTP 401, 403, invalid API key | No; fix credentials or permissions |
| Invalid request | HTTP 400, model does not support option | No; fix the request |
| Context/output limit exceeded | Prompt too long or model limit | Do not retry as-is; trim or adjust configuration |
| Content refused | Provider/model returns refusal | Do not retry to circumvent policy |
| Business error | Order not found, user lacks permission | No |
| Client cancel | User closes connection or cancels request | Do not continue canceled work |

The HTTP codes above are common guidelines. Providers may use custom codes or exceptions; for instance, 5xx is not always safe to retry, while some 4xx errors may represent rate limits or transient states. Prioritize provider error codes and documentation over status codes alone.

In Spring AI, integrations may throw either common abstraction exceptions or provider-specific exceptions. An adapter layer at the application boundary should classify them into retryable/non-retryable groups so policies do not depend on scattered exception types across services.

Example of two domain-level exceptions:

~~~java
public class RetryableAiProviderException extends RuntimeException {
    public RetryableAiProviderException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class NonRetryableAiException extends RuntimeException {
    public NonRetryableAiException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

The provider adapter catches the original exception, reads the status/error code, and maps it to these two groups. Never wrap every error in RetryableAiProviderException, or the retry policy will repeat credential and malformed-request failures.

## 3. What Is Exponential Backoff?

Exponential backoff increases the wait interval after each failure. Instead of retrying immediately, the application waits progressively longer to give the provider time to recover and to reduce concurrent requests.

A commonly used formula:

\[
d_n = \min(d_{\max}, d_0 \times m^{n-1})
\]

Where:

- \(d_n\): wait duration before the \(n\)-th retry.
- \(d_0\): initial wait interval.
- \(m\): multiplier, typically greater than 1.
- \(d_{\max}\): maximum wait duration.

For example, with an initial wait of 200 ms, multiplier 2, and max delay 2 seconds:

| Retry Attempt | Nominal Wait |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 2,000 ms (capped at maximum) |

Backoff slows the request cadence when a provider is degraded. However, if every instance follows the exact same wait schedule, they may wake up and send requests simultaneously. That is why jitter is needed.

## 4. Jitter Prevents Synchronized Retries

Jitter adds randomness to wait durations so clients do not retry at the exact same instant. A common approach is full jitter:

\[
d_n^{actual} \sim U(0, d_n)
\]

This means picking a random duration between 0 and the backoff ceiling for that attempt. Another variant is equal jitter, keeping one fixed portion and randomizing the remainder. Libraries may offer their own jitter algorithms; document the chosen algorithm so benchmark results remain comparable.

For example, if nominal backoff is 800 ms and full jitter is used, actual wait times fall between 0–800 ms. Jitter does not increase attempt counts; it only spreads out retry timestamps.

If the provider sends a Retry-After header, prioritize honoring the duration requested by the provider within the application's deadline. The value may represent seconds or an HTTP-date depending on the protocol. Do not retry sooner merely because local backoff is shorter.

## 5. Distinguishing Attempts from Retries

Two easily confused terms:

- **Attempt:** a single execution, including the initial call.
- **Retry:** a subsequent call after an initial failure.

If configured for at most 3 attempts, there are 3 calls total: 1 initial call and up to 2 retries. Some library APIs name `maxAttempts` after total calls; some reactive APIs use `maxRetries` for calls after the first failure.

Always verify the semantics of the library you use. When documenting configurations or dashboards, state explicitly "3 attempts (1 initial + 2 retries)" to prevent discrepancies.

## 6. Setting Attempt Limits and Deadlines

Retries need bounds at multiple levels:

1. **Max attempts:** maximum number of executions for an operation.
2. **Per-attempt timeout:** maximum duration for each provider call.
3. **Overall deadline:** total time the business request is allowed to consume, including all backoff waits.
4. **Concurrency limit:** number of concurrent requests allowed toward the provider.
5. **Retry budget:** cap on the ratio or number of retries over a time window so load is not amplified.

Never configure max attempts while ignoring the deadline. For instance, 4 attempts each with a 20-second timeout plus growing backoff waits can keep an HTTP request waiting far too long. If the client only waits 10 seconds, the retry policy must stop before the client's deadline expires.

A request should only retry when enough time remains for at least one more attempt. Once the deadline expires, return a normalized timeout error and record the final cause.

## 7. Configuring RetryTemplate for Synchronous Calls

For synchronous flows using `ChatClient.call()`, you can wrap the call with Spring Retry's `RetryTemplate`. The following example allows three total attempts, exponential backoff, and retries only classified exceptions:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.support.RetryTemplate;

@Configuration
public class AiRetryConfiguration {

    @Bean
    RetryTemplate aiRetryTemplate() {
        return RetryTemplate.builder()
            .maxAttempts(3)
            .exponentialBackoff(200, 2.0, 2_000)
            .retryOn(RetryableAiProviderException.class)
            .build();
    }
}
~~~

`maxAttempts(3)` in Spring Retry includes the initial call. With this configuration, the application performs at most 1 initial call and 2 retries. `exponentialBackoff` sets an initial wait of 200 ms, multiplier 2, and max interval 2,000 ms.

Service example:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.retry.support.RetryTemplate;
import org.springframework.stereotype.Service;

@Service
public class RetryingAiService {

    private final ChatClient chatClient;
    private final RetryTemplate aiRetryTemplate;

    public RetryingAiService(
            ChatClient.Builder builder,
            RetryTemplate aiRetryTemplate) {
        this.chatClient = builder.build();
        this.aiRetryTemplate = aiRetryTemplate;
    }

    public String answer(String question) {
        return aiRetryTemplate.execute(context ->
            chatClient.prompt()
                .user(question)
                .call()
                .content()
        );
    }
}
~~~

This example only retries when the exception leaving the callback is `RetryableAiProviderException`. Consequently, an adapter or error translator is needed to map actual provider exceptions before they reach `RetryTemplate`. If `ChatClient` throws an unmapped raw exception, this policy will not retry it.

The example `RetryTemplate` does not show jitter, `Retry-After`, or an overall deadline. For production, add an appropriate policy/backoff and ensure HTTP client/provider timeouts are smaller than remaining request time. Ensure builder APIs and Spring Retry dependencies match your project version.

## 8. Retrying in Reactor with retryWhen

For reactive or streaming APIs, you can use Reactor's `retryWhen`. The following example allows up to 2 retries after the initial subscription, uses exponential backoff and jitter, and retries only before the first content is emitted:

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.util.retry.Retry;

@Service
public class RetryingStreamService {

    private final ChatClient chatClient;

    public RetryingStreamService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<String> stream(String question) {
        return Flux.defer(() -> {
            AtomicBoolean contentSent = new AtomicBoolean(false);

            return Flux.defer(() -> chatClient.prompt()
                    .user(question)
                    .stream()
                    .content())
                .doOnNext(chunk -> {
                    if (chunk != null && !chunk.isEmpty()) {
                        contentSent.set(true);
                    }
                })
                .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                    .maxBackoff(Duration.ofSeconds(2))
                    .jitter(0.5)
                    .filter(error ->
                        !contentSent.get() && isRetryable(error)));
        });
    }

    private boolean isRetryable(Throwable error) {
        return error instanceof RetryableAiProviderException;
    }
}
~~~

`Retry.backoff(2, ...)` performs 2 retries after the initial subscription. `contentSent` is created inside the outer `Flux.defer` outside the retry, so it preserves a subscriber's state across resubscriptions without being shared across separate requests.

Once the first chunk has been sent downstream to the client, the code stops retrying. Retrying the entire source after partial content was emitted could make the new call produce a different answer, causing the client to receive duplicated openings or two inconsistent answers stitched together. Resuming after content has been sent requires a resume protocol that persists outputs/cursors; re-calling the model is not resuming.

Do not retry when the subscriber has canceled. Also verify timeouts and cancellation behavior in the provider adapter, because resubscribing can initiate a new billable request.

## 9. Using Provider Built-in Retries and Avoiding Stacked Retries

Some Spring AI provider starters include their own retry configuration for HTTP requests to the provider. Property names, defaults, and retryable exception groups depend on the Spring AI version and integration in use. Check the documentation of your current starter before enabling it.

You can pick one of two primary boundaries:

- Retry at the adapter/provider layer when handling HTTP and connection errors before results enter the business layer.
- Retry at the service/use-case layer when applying task-specific policies, deadlines, idempotency, or multi-service coordination.

Avoid accidentally enabling multiple retry layers. For example, a provider adapter with 3 attempts, an outer `RetryTemplate` with 3 attempts, and a gateway retrying twice can produce far more calls than intended. When each layer retries independently, maximum request counts can multiply.

Designate a single primary owner for retries, document which layer retries, and calculate total maximum calls across the entire pipeline. Other layers should propagate normalized errors up for the central policy to decide.

## 10. Retrying Safely with Side Effects

Calling a model to generate text does not normally update business databases directly, though it still consumes quota and incurs cost. Tool calling complicates matters: a single model request may invoke tools that create orders, send emails, process payments, or mutate state.

If a request times out after a tool succeeded but before the application received the response, retrying the entire conversation may invoke the tool a second time. This is an ambiguous outcome that cannot be solved by backoff alone.

For tools with side effects:

1. Use a stable idempotency key for each business action.
2. Persist execution state and outcomes keyed by that ID.
3. On retry, check whether the action has already completed before executing again.
4. Separate preparation/preview steps from commit steps when user confirmation is needed.
5. Do not retry permission, validation, or business logic errors.

For example, a payment creation tool should accept a backend-managed idempotency key. If the payment provider processed the transaction but the response was lost, a repeat call with the same key must return the existing transaction result rather than creating a second charge.

## 11. Handling HTTP 429 and Retry-After

HTTP 429 usually indicates the client sent too many requests within a time window. If the response includes `Retry-After`, the application should wait at least the indicated duration before retrying, within the request's deadline.

Handling steps:

1. Read the status/error code and `Retry-After` header if returned by the provider.
2. Parse the value into a valid wait duration; handle both integer seconds and HTTP-date formats if needed.
3. Enforce max delay and overall deadline caps.
4. Add jitter if compatible with the provider contract, without retrying earlier than the provider allows.
5. Cap attempt counts and record rate limit metrics.

Rate limits are not solved by retries alone. Reduce concurrency, throttle call rates, apply queues or token buckets, and allocate quotas per tenant/use case. If the system hits 429 continuously, raising max attempts only makes requests wait longer and burn more resources.

## 12. Combining Timeouts, Circuit Breakers, and Concurrency Limits

Retries address short-lived errors; circuit breakers stop calling a consistently failing dependency. Concurrency limits prevent too many simultaneous requests from exhausting resources or breaching quotas.

A protective call chain typically includes:

- Per-call timeout for each provider invocation.
- Overall deadline for the use case.
- Retries with backoff/jitter and max attempts.
- Circuit breaker opening when failure rate crosses a threshold.
- Bulkhead or concurrency limit capping simultaneous requests.
- Rate limiter pacing calls within quota.

Decorator ordering affects behavior. For example, placing a circuit breaker outside retries counts one business request as a single failure after retries exhaust; placing it inside counts every attempt. Choose the order based on your metrics and protection goals, then verify it with simulated failure tests.

Never use retries instead of a circuit breaker during prolonged provider outages. When the circuit breaker is open, fail fast or switch to a well-designed fallback.

## 13. Retries and Streaming: Do Not Replay Already-Sent Content

With `ChatClient.stream()`, errors can arise before the first chunk or after several chunks have been sent. The two cases need different policies:

| Error Timing | Recommended Behavior |
|---|---|
| Before first content | May retry if error is retryable and deadline remains |
| After delta emitted | Do not auto-retry the entire stream |
| Client cancel | Stop upstream, do not retry |
| Provider sends terminal error | Classify error and return appropriate status |

If the API uses SSE, once `start` or `delta` events are emitted, the HTTP response is committed. If an error occurs, emit a contract-defined error event and close the stream. Do not restart the model and append new output onto old text.

An advanced solution is persisting deltas with sequence numbers in an event store. When a client disconnects, the server can replay stored events from a cursor. That is replaying previously saved output, not retrying model generation.

## 14. Environment-Specific Configuration Examples

Externalize retry settings into configuration so they can be tuned per environment:

~~~yaml
app:
  ai:
    retry:
      max-attempts: 3
      initial-backoff: 200ms
      max-backoff: 2s
      multiplier: 2.0
      jitter: 0.5
      attempt-timeout: 8s
      overall-deadline: 15s
~~~

This is an illustrative application-specific configuration structure, not default standard Spring AI properties. You can bind it to `@ConfigurationProperties` and construct a `RetryTemplate`, Reactor Retry, or policy for your chosen resilience library.

Do not set limits overly high simply to hide visible errors. Appropriate values depend on SLAs, client timeouts, provider limits, prompt/output sizes, and cost. Production and test environments should use separate configurations so benchmarks do not generate unintended traffic.

## 15. Observing and Recording Retries

Every request should emit enough telemetry to tell whether retries aid recovery or amplify incidents:

- Provider, model, and use case.
- Actual attempt and retry counts.
- Normalized error group and HTTP status/error code.
- Chosen backoff and whether `Retry-After` was applied.
- Per-attempt duration and total request duration.
- Final outcome: success, exhausted, timeout, cancel, or circuit open.
- Token usage/cost if returned by the provider and safe to record.

Track post-retry success rate, retry exhaustion rate, 429 count, 5xx count, total retries by provider, and p95/p99 latency. Avoid high-cardinality metric labels such as prompts, user IDs, or request IDs. Put correlation IDs in traces/logs and mask sensitive content.

If retry counts spike rapidly, that often signals provider overload or misconfigured concurrency. Investigate the root cause rather than merely raising retry limits.

## 16. Testing Retry Policies

Do not test retries by calling a real model repeatedly in unit tests. Use mocks/fakes to verify call counts, wait timings, and error classification:

1. Retryable error followed by success: verify retry call and final result.
2. Non-retryable error: verify only one call is made.
3. Persistent retryable error: verify stopping at max attempts.
4. Timeout: verify deadline is not exceeded.
5. 429 with Retry-After: verify no retry occurs before the allowed time.
6. Client cancel: verify no new retries are triggered.
7. Stream fails after delta: verify no resubscription and no duplicated content.
8. Tool side effect: verify idempotency prevents duplicate actions.

With jittered backoff, do not assert an exact random delay. Inject a clock/random source or assert valid bounds. Use virtual time in Reactor when testing reactive retries so tests do not sleep in real time.

Unit test example for `RetryTemplate` on temporary errors:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.retry.support.RetryTemplate;

class AiRetryPolicyTest {

    @Test
    void shouldSucceedAfterTransientFailures() {
        RetryTemplate retryTemplate = RetryTemplate.builder()
            .maxAttempts(3)
            .fixedBackoff(1)
            .retryOn(RetryableAiProviderException.class)
            .build();

        AtomicInteger attempts = new AtomicInteger();

        String result = retryTemplate.execute(context -> {
            if (attempts.incrementAndGet() < 3) {
                throw new RetryableAiProviderException(
                    "Temporary provider failure", null);
            }
            return "ok";
        });

        assertThat(result).isEqualTo("ok");
        assertThat(attempts).hasValue(3);
    }
}
~~~

This test uses a minimal fixed backoff to run fast and verify Spring Retry's `maxAttempts` semantics. Production configurations can apply exponential backoff, jitter, timeouts, and custom classifiers.

## 17. Common Retry Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Retrying every exception | Repeats config, auth, and validation errors | Retry only classified transient error groups |
| Immediate retries | Increases load while provider is overloaded | Exponential backoff and jitter |
| Missing max attempts | Requests hang or loop endlessly | Set attempt limits and deadlines |
| Confusing attempts with retries | More calls made than intended | Explicitly document initial + retries |
| Enabling retries at multiple layers | Request volume multiplies | Choose one primary orchestration layer and compute total calls |
| Retrying stream after deltas emitted | Duplicated text or two mismatched answers merged | Retry only before first content or replay saved output |
| Retrying non-idempotent side-effect tools | Duplicate payments, emails, or updates | Idempotency keys and confirmation checks |
| Ignoring Retry-After | Ongoing rate limit violations | Honor provider-requested wait time |
| Missing telemetry | Hard to tell if retries help or worsen outages | Track attempts, errors, backoff, and final outcomes |

## 18. Process for Building a Retry Policy

1. Identify the operation boundary to retry: provider call, tool call, or entire use case.
2. Classify errors into retryable and non-retryable.
3. Choose max attempts, initial backoff, multiplier, and max delay.
4. Add jitter and respect `Retry-After` if returned by the provider.
5. Set per-attempt timeouts and an overall deadline.
6. Verify idempotency before retrying operations with side effects.
7. For streaming, retry only before content emission or replay saved output.
8. Avoid stacked retries across provider, service, and gateway layers.
9. Record metrics/traces for every attempt and final outcome.
10. Test transient errors, permanent errors, timeouts, cancellations, and provider overload scenarios.

Retries, exponential backoff, and attempt limits help Spring AI applications recover from transient errors while keeping latency, cost, and load under control. Retry only recoverable errors, wait progressively with jitter, honor deadlines, and enforce idempotency for operations with side effects. For streaming, stop retrying once content has been sent to prevent duplicate or inconsistent responses. A clearly classified and observable policy makes systems more resilient when providers or networks experience disruptions.
