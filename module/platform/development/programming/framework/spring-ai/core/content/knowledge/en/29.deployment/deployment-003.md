# Configuring Rate Limits, Timeouts, and Concurrency Limits

## Learning Objectives

After this lesson, you will be able to:

- Distinguish request rate limits, token quotas, concurrency limits, and provider limits.
- Set input limits, output token caps, and per-tenant usage budgets.
- Configure timeouts for connection acquisition, connection setup, response waiting, and the overall request.
- Limit concurrent AI requests using bulkheads or semaphores.
- Manage quotas and concurrency when running multiple application replicas.
- Control streaming, cancellation, retries, and backpressure to avoid excessive resource consumption.
- Monitor metrics and run load tests to tune limits to actual capacity.

## 1. Why Are Limits and Timeouts Needed?

A request to `ChatModel` or `ChatClient` can consume multiple types of resources: HTTP connections, sockets, threads or event loop capacity, memory to hold prompts and responses, input/output tokens, provider quota, and waiting time. A streaming request can hold a connection open for the entire time the model generates content.

Without limits, a client can send too many requests, an oversized prompt can drive up costs, or many long-running streams can exhaust processing capacity. Without timeouts, requests can hold resources indefinitely when the provider or network hangs.

A Spring AI application should control at least four dimensions:

1. **Usage quotas:** the number of requests and tokens allowed per user, tenant, or time window.
2. **Per-request limits:** input size, context size, and output tokens.
3. **Concurrency:** the number of requests or streams processed simultaneously.
4. **Time limits:** connection wait time, provider response time, stream idle intervals, and total deadline.

Application-layer limits complement provider quotas; they do not replace them. The provider can still return rate limits or reject requests when the account, model, or deployment region reaches its limits.

## 2. Distinguishing Rate Limits, Token Quotas, and Concurrency Limits

Three mechanisms are often confused:

| Mechanism | What does it limit? | Example |
| --- | --- | --- |
| Rate limit | Number of requests over a time window. | A tenant is allowed at most 60 requests per minute. |
| Token quota | Number of tokens allowed within a time window or budget. | A tenant is allowed at most 500,000 tokens per day. |
| Concurrency limit | Number of requests running simultaneously at a given instant. | At most 20 in-flight AI requests. |

Rate limits protect against request bursts. Token quotas control consumption and cost. Concurrency limits protect in-use resources and concurrent processing capacity.

A tenant can stay below the rate limit yet still exceed concurrency if requests take a long time. Conversely, a tenant can send requests sequentially yet consume too many tokens in a day. Therefore, a production system typically needs all three working together.

## 3. Setting Input and Output Limits

Before calling the model, the application should check:

- HTTP request size and attached file byte sizes.
- Character counts or item counts in messages/history.
- Estimated tokens for the prompt, system instructions, tool schemas, and retrieved context.
- Maximum tokens reserved for output.
- Total projected token budget for the request.
- Context window support of the selected model.

Do not use character count as an exact proxy for token count. The character-to-token ratio varies by language, source code, JSON, and multimodal content. Across Vietnamese, English, code, and images, token consumption can differ significantly.

Use a tokenizer or token counter matching the model/provider whenever possible. If only an estimate is available, apply a safety margin and verify actual limits before sending. RAG content, conversation history, system prompts, and tool schemas must all be counted toward the context budget.

Set output token limits using options supported by the provider/model. Field names and configuration mechanisms may differ across starters and Spring AI versions; verify the specific option rather than assuming all models support the same parameter. Never merely ask the model to "answer concisely" in the prompt and treat that as a technical limit.

## 4. Configuring Limits in Spring Boot

Application-owned limits can be grouped in `@ConfigurationProperties` for centralized validation and management:

```java
import java.time.Duration;

import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.ai.limits")
public record AiLimitsProperties(
        @Positive int maxConcurrentRequests,
        @Positive int requestsPerMinute,
        @Positive int maxEstimatedInputTokens,
        @Positive int maxOutputTokens,
        @Positive long dailyTokenQuota,
        @NotNull Duration requestDeadline,
        @NotNull Duration streamIdleTimeout) {

    public AiLimitsProperties {
        if (requestDeadline == null || requestDeadline.isNegative()
                || requestDeadline.isZero()) {
            throw new IllegalArgumentException("requestDeadline must be greater than 0");
        }
        if (streamIdleTimeout == null || streamIdleTimeout.isNegative()
                || streamIdleTimeout.isZero()) {
            throw new IllegalArgumentException("streamIdleTimeout must be greater than 0");
        }
    }
}
```

Register the properties using `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(AiLimitsProperties.class)`. A validation dependency is required so `@Positive` and `@NotNull` annotations are enforced. The constructor checks further illustrate requiring positive durations.

Example configuration:

```yaml
app:
  ai:
    limits:
      max-concurrent-requests: 24
      requests-per-minute: 120
      max-estimated-input-tokens: 12000
      max-output-tokens: 1500
      daily-token-quota: 500000
      request-deadline: 60s
      stream-idle-timeout: 15s
```

The `app.ai.limits` namespace is application-defined configuration, not a standard property across all Spring AI providers. The numbers above are starting examples only; tune them based on the model, quota, cost, replica count, and measured load.

Do not allow clients to send these limits in the request body to raise their own quotas. Different policies may exist per tenant, but the server must retrieve policies from configuration or a protected data store.

## 5. Quotas by User, Tenant, and Model

Application-wide limits may not suffice when multiple tenants share a service. Quotas should be defined across one or more dimensions:

- User: prevent a single account from excessive usage.
- Tenant/organization: control organizational budgets.
- Model/provider: comply with each deployment's individual quota.
- Task: long analytical tasks may have a different budget than short answers.
- Time window: per minute, hour, day, or billing cycle.

The tenant ID must come from the security context or an authenticated server source. Never trust a tenant ID supplied by a prompt or model output.

When both per-tenant and per-provider quotas exist, a request must satisfy both. When a tenant still has budget but the provider has reached its limit, the request may still be rejected or queued. Conversely, remaining provider quota does not mean a tenant is allowed to exceed its own budget.

## 6. Managing Token Budgets via Reservation

Token quotas are hard to enforce accurately before the model responds because output tokens are unknown beforehand. One approach is to reserve budget prior to the request and then settle against actual usage:

1. Estimate input tokens from the prompt, history, context, and tool schemas.
2. Reserve the input estimate plus the output token cap for the tenant.
3. If quota is insufficient, reject before calling the provider.
4. Once the response completes, extract actual usage from metadata if the provider returns it.
5. Settle the reservation against actual usage and refund the unused portion.
6. If the request fails or is canceled, apply release/charge rules according to usage recorded by the provider.

With streaming, usage may appear only in the final metadata or may not be fully exposed by the adapter. In that case, hold the reservation until the outcome is known, use a conservative estimate, or reconcile from provider usage reports. Do not assume every chunk contains usage.

Reservations must have an ID and state to avoid double-charging quota during retries, duplicate callbacks, or canceled requests. Timeouts and cleanup are needed for abandoned reservations.

Example application-defined quota service contract:

```java
import java.util.Optional;

import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import reactor.core.publisher.Mono;

public interface ModelGateway {
    Mono<ChatResponse> call(Prompt prompt, long outputTokenCap);
}

public interface UsageExtractor {
    Optional<Long> totalTokens(ChatResponse response);
}

public interface TokenQuotaService {

    QuotaReservation reserve(
            String tenantId,
            long estimatedInputTokens,
            long reservedOutputTokens);

    void settle(QuotaReservation reservation, long actualTokens);

    void release(QuotaReservation reservation);
}

public record QuotaReservation(
        String reservationId,
        String tenantId,
        long reservedTokens) {
}
```

These are illustrative interfaces for application policy, not Spring AI APIs. The implementation must update quotas atomically so two concurrent requests cannot read the same balance and both exceed the limit.

A reactive call flow can use reservations as follows. `UsageExtractor` is an application-defined adapter to read usage from response metadata for the active provider:

```java
public Mono<ChatResponse> callWithQuota(
        String tenantId,
        Prompt prompt,
        long estimatedInputTokens,
        long outputTokenCap) {

    QuotaReservation reservation = quotaService.reserve(
            tenantId, estimatedInputTokens, outputTokenCap);

    return modelGateway.call(prompt, outputTokenCap)
            .doOnSuccess(response -> {
                long actualTokens = usageExtractor.totalTokens(response)
                        .orElse(reservation.reservedTokens());
                quotaService.settle(reservation, actualTokens);
            })
            .doOnError(error -> quotaService.release(reservation))
            .doOnCancel(() -> quotaService.release(reservation));
}
```

This snippet assumes `modelGateway.call(...)` returns `Mono<ChatResponse>` and `quotaService`, `usageExtractor`, and `modelGateway` are injected. For synchronous APIs, you can wrap the result in a `Mono` or use an equivalent workflow. If the provider already billed for a failed request, do not blindly release the entire reservation; reconcile against provider-reported usage/billing. For streaming, settlement typically happens on the terminal event or via separate usage reporting.

## 7. Request Rate Limiting

A rate limiter controls request velocity over a time window. Common algorithms:

| Algorithm | Characteristics | When appropriate |
| --- | --- | --- |
| Fixed window | Counts requests in fixed intervals. | Simple, easy to implement; can allow bursts at window boundaries. |
| Sliding window | Counts requests over a sliding window. | Smoother limiting, requires storing more state. |
| Token bucket | Tokens refill at a steady rate; requests consume tokens. | Allows bounded bursts while maintaining an average rate. |
| Leaky bucket | Processes requests at a relatively steady outflow rate. | Smooths bursts and shapes traffic. |

You can use Spring Cloud Gateway, a Redis-backed limiter, or a suitable resilience library. When multiple application instances serve the same tenant, an in-memory limiter inside each instance does not enforce a system-wide quota.

Rate-limit responses should include a stable error code and a retry time when determinable. For HTTP APIs, return `429 Too Many Requests` and `Retry-After` where appropriate. Never return internal error details or another tenant's quota information.

## 8. Limiting Concurrency with Bulkheads

Concurrency limits control how many requests hold processing resources. In a reactive service, a `Semaphore` can cap the number of active streams:

```java
import java.util.concurrent.Semaphore;

import org.springframework.stereotype.Component;
import reactor.core.publisher.Flux;

@Component
public class AiConcurrencyLimiter {

    private final Semaphore permits;
    private final StreamingGateway gateway;

    public AiConcurrencyLimiter(
            AiLimitsProperties limits,
            StreamingGateway gateway) {
        this.permits = new Semaphore(limits.maxConcurrentRequests());
        this.gateway = gateway;
    }

    public Flux<String> stream(String prompt) {
        return Flux.defer(() -> {
            if (!permits.tryAcquire()) {
                return Flux.error(new AiCapacityExceededException());
            }

            return Flux.defer(() -> gateway.stream(prompt))
                    .doFinally(signal -> permits.release());
        });
    }
}
```

The `StreamingGateway` and `AiCapacityExceededException` types are application-specific contracts; for example, they can be declared as follows:

```java
public interface StreamingGateway {
    Flux<String> stream(String prompt);
}

public final class AiCapacityExceededException extends RuntimeException {
    public AiCapacityExceededException() {
        super("AI concurrency limit reached");
    }
}
```

`doFinally` runs when the publisher completes, errors, or is canceled, ensuring the permit is released across normal termination paths. `Flux.defer` ensures a permit is acquired only upon subscription and the upstream publisher is created after acquiring the permit. `AiCapacityExceededException` is an application-defined exception and must be mapped to an appropriate response.

The semaphore in this example limits concurrency within a single JVM only. It is not a distributed limiter. When the application runs multiple replicas, total requests can reach the number of replicas times permits per replica. Enforce limits at a gateway or use an atomic distributed mechanism when a cluster-wide quota is needed.

Do not instantiate `new Semaphore(...)` per request; the semaphore must be a shared component with a clear lifecycle. If fairness or waiting for permits instead of immediate rejection is required, define a queue limit and permit wait timeout to prevent unbounded backlogs.

## 9. Per-Tenant or Per-Model Concurrency Limits

A global limiter protects total capacity, yet can allow one tenant to exhaust all slots. Multiple layers of limits can be applied:

1. Overall instance request limit.
2. Per-tenant concurrent request limit.
3. Per-provider/model request limit.
4. Separate limits for streaming or long-running tasks.

Each request must acquire permits at every required layer and release them on every exit path. Avoid creating an unbounded map of semaphores keyed by tenant ID because tenant counts can grow continuously; use an evicting cache or centralized limiter.

For models/providers with separate quotas, per-route limits prevent one overloaded model from starving another model that still has capacity. However, do not automatically reroute requests to another model if the alternative route does not meet data policies, capabilities, or budgets.

## 10. Configuring Timeouts per Layer

No single timeout covers every phase. Clearly define where each timeout applies:

| Timeout | Scope | On expiration |
| --- | --- | --- |
| Pool acquire timeout | Waiting for an idle connection from the pool. | Rejects the request if no connection is acquired in time. |
| Connect timeout | Establishing the TCP/TLS connection to the provider. | Aborts the pending connection attempt. |
| Response/read timeout | Waiting for a response or next data per transport semantics. | Cancels or terminates the call per client configuration. |
| Stream idle timeout | Interval without any new chunk. | Terminates a silent stream. |
| Request deadline | Total time allowed for the entire AI request. | Cancels the workflow when the deadline is exceeded. |
| Queue/permit wait timeout | Waiting for permission to enter processing. | Rejects or signals overload. |

HTTP client timeouts may differ across `RestClient`, `WebClient`, Reactor Netty, and dedicated SDKs. Configure them on the exact transport the provider integration actually uses. Setting timeouts too short can abort legitimate requests with long prompts or models that need time to generate output.

Example when a provider integration allows customizing a Reactor Netty `WebClient`:

```java
import java.time.Duration;

import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider pool = ConnectionProvider.builder("ai-provider")
        .maxConnections(50)
        .pendingAcquireTimeout(Duration.ofSeconds(2))
        .build();

HttpClient httpClient = HttpClient.create(pool)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
        .responseTimeout(Duration.ofSeconds(45));

WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(httpClient))
        .build();
```

This is an illustrative transport configuration, not a universal configuration for all provider starters. Use it only when the provider integration exposes an extension point accepting `WebClient` or `WebClient.Builder`; if a starter uses another transport, configure it via the mechanism supported by that integration. A manually created pool must be disposed on application shutdown. The values of 50 connections, 2-second acquire, 3-second connect, and 45-second response are examples only and must be tuned against real load.

## 11. Distinguishing Idle Timeout and Total Deadline

With `Flux`, `timeout(Duration)` typically limits the wait time for the next signal. Each new chunk can reset the timer. This detects a stalled stream, not the end-to-end total time limit.

Example applying an idle timeout:

```java
Flux<String> stream = gateway.stream(prompt)
        .timeout(limits.streamIdleTimeout());
```

If a model emits a chunk every 10 seconds and the idle timeout is 15 seconds, the stream can run far longer than 15 seconds. Thus, requests also need an overall deadline.

With a reactive publisher, a deadline publisher can signal an error termination:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<String> withDeadline(
        Flux<String> source,
        Duration idleTimeout,
        Duration totalDeadline) {

    return source
            .timeout(idleTimeout)
            .takeUntilOther(Mono.delay(totalDeadline)
                    .then(Mono.error(new TimeoutException("AI request deadline exceeded"))));
}
```

Here `timeout(idleTimeout)` errors if the stream stays silent too long; the publisher passed to `takeUntilOther` errors after the total deadline. When the source finishes first, the deadline publisher is canceled. Test both scenarios: a silent stream and a stream still emitting chunks beyond the total deadline.

For synchronous or single-response `Mono` calls, use a total timeout on the appropriate publisher. For synchronous HTTP requests, configuring response timeouts at the transport layer remains necessary. The business deadline should include quota/permit wait time, retries, and provider calls—not only model generation time.

## 12. Timeouts and Cancellation in Streaming

When the total deadline expires or the client cancels the stream, the subscription must be canceled so upstream has the chance to close the response body and release the connection. Cancellation in Reactor does not guarantee every provider halts computation immediately, but the application must propagate cancellation through adapters and transports.

Verify:

- When the client closes the connection, is the server subscription canceled?
- When the subscription is canceled, is the HTTP response body or SDK stream closed?
- Is the concurrency permit released?
- Is the token reservation settled or released?
- Do metrics distinguish client cancellation from timeouts and provider failures?

For SSE streams, once the response has begun sending, the server usually cannot change the HTTP status when a timeout occurs. Define an error event with a safe code if the product needs to notify the client of timeouts. Never continue streaming indefinitely after the client has disconnected.

## 13. Retries Must Stay Within Deadlines and Quotas

Retries can improve reliability against transient errors, yet each attempt can consume request quota, tokens, and time. A policy must define:

- Which error types are retried.
- Maximum attempt count.
- Backoff, jitter, and `Retry-After`.
- Total deadline encompassing all attempts.
- How quota is accounted for failed attempts.
- Stopping conditions when the client cancels.
- No automatic retries after partial output has already been emitted unless there is an explicit reset protocol.

Do not retry authentication errors, nonexistent models, unsupported options, or requests exceeding fixed limits. Do not retry user-initiated cancellations. Avoid configuring independent retries at the gateway, service, and HTTP client without accounting for total attempts.

## 14. Coordinating with Provider Quotas

Providers typically enforce their own limits such as requests per minute, tokens per minute, concurrent requests, context windows, or file sizes. These limits can vary by model, project, region, and account tier.

During deployment:

1. Check provider quotas for the actual model and project.
2. Set internal limiters at or below safe operating levels, accounting for multiple replicas.
3. Monitor rate-limit responses and `Retry-After`.
4. Prevent all instances from retrying simultaneously at a fixed time.
5. Include backoff with jitter and circuit breakers when the provider degrades.
6. Separate tenant quotas from upstream quotas so one tenant cannot consume the entire budget.

If the provider returns final usage, reconcile against internal reservations. If the provider does not return usage for streaming, use estimates or billing/usage reports as supported by the integration.

## 15. Multi-Replica Deployments

An in-memory semaphore or token bucket knows only the state of a single process. For example, with 4 replicas each allowing 20 concurrent requests, the system can send up to roughly 80 concurrent requests to the provider, not counting other clients sharing the project.

To enforce cluster-wide limits, you can:

- Place a rate limiter at a shared API gateway.
- Use Redis with atomic operations/Lua scripts for token buckets or quota counters.
- Use distributed semaphores/leases with TTLs to manage concurrency.
- Allocate static quotas per replica and adjust based on running replica count.
- Use an internal provider gateway to pool quotas and centralize routing.

Distributed limiters must handle instance crashes and held permits. For concurrency permits, leases should use TTLs, heartbeats, or safe release mechanisms. Too short a TTL can reissue permits while an old request is still running; too long a TTL can hold capacity after an instance dies.

Autoscaling changes replica count and total concurrency. If quotas are allocated per instance, update allocations during scale-out/scale-in. For tenant-wide quotas, a shared atomic counter is usually easier to keep consistent.

## 16. Observing Limits and Timeouts

Track metrics by tenant class, provider, and model, while avoiding high-cardinality labels like personal IDs or prompts.

| Metric | What to observe |
| --- | --- |
| Request rate | Requests over time and rate-limited percentage. |
| Token usage | Actual input/output tokens, estimates, and remaining quota. |
| Active concurrency | In-flight requests/streams compared against limits. |
| Rejected by limiter | Requests rejected due to exhausted permits or quotas. |
| Queue/permit wait | Time spent waiting to enter processing. |
| Pool acquire latency | Time spent waiting for a connection. |
| Connect latency | Time spent establishing connections. |
| Provider latency | Time waiting for a response or first chunk. |
| Stream idle timeout | Streams terminated due to lack of chunks. |
| Request deadline exceeded | Requests exceeding the total deadline. |
| Cancellation | Streams canceled by clients and cancellation timing. |
| Provider 429/5xx | Upstream quota status and availability. |

Logs should include correlation ID, route/model, limit type triggered, and policy version. Never log API keys, authorization headers, or full prompts. If per-tenant quota investigation is needed, use internal IDs in access-controlled logs rather than metric labels.

## 17. Testing Limits, Timeouts, and Concurrency

Tests should cover:

- Inputs exceeding byte limits, context token limits, or output token caps.
- Request rates exceeding quota within a time window.
- Token reservation success, failure, settlement, and release.
- Two concurrent requests contending for quota to verify atomic updates.
- Concurrency reaching the limit and subsequent requests being rejected or queued per policy.
- Permits being returned on stream completion, error, and cancellation.
- Pool acquire, connect, and response timeouts.
- Stream idle timeouts and total deadlines.
- Client cancellation propagating upstream.
- Multiple replicas sharing quotas or concurrency limiters.
- Retries respecting the total deadline and not double-charging quota.

Unit tests use fake clocks or virtual time to test windows and timeouts without `Thread.sleep()`. Integration tests can use a Redis test instance, mock HTTP server, and provider stub. Load tests should simulate both short requests and long streams; testing only short requests can hide long streams occupying concurrency.

## 18. Tuning Limits via Load Testing

Do not choose concurrency solely based on CPU count. Model inference runs on an external provider; appropriate limits depend on upstream quota, connection hold duration, output length, stream count, and replica count.

A tuning workflow:

1. Define p95/p99 latency targets and error rates for each task.
2. Start with low concurrency and explicit request/token limits.
3. Step up load while measuring active requests, pending requests, provider 429s, timeouts, and cost.
4. Separate metrics for synchronous and streaming requests.
5. Verify behavior when the provider slows down or stops responding.
6. Choose limits with headroom for bursts and autoscaling.
7. Repeat after changing models, providers, prompt sizes, or replica counts.

Little's Law can help estimate active requests: average concurrency is approximately throughput multiplied by average processing time. This is a load estimate, not a final configuration value. Use p95/p99, bursts, provider quotas, and load test results to set operational thresholds.

## 19. Common Configuration Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Limiting only requests/second | A single request can consume excessive tokens. | Combine input/output token caps and token quotas. |
| Limiting only tokens | Many small requests can still overload connections/providers. | Add rate limits and concurrency limits. |
| Using per-replica semaphores as cluster-wide quotas | Total concurrency scales up with replica count. | Use a distributed limiter or partition quotas. |
| Configuring only response timeout | Requests can wait too long on pools or connects. | Configure acquire, connect, read, and total deadlines. |
| Confusing stream idle timeout with total deadline | Streams with sparse chunks run indefinitely. | Set separate idle timeouts and absolute deadlines. |
| Not releasing permits on cancel | Permits leak and processing capacity degrades. | Use `doFinally` or an equivalent cleanup mechanism. |
| Retrying endlessly on provider 429s | Increases load, cost, and wait times. | Apply backoff, jitter, `Retry-After`, and max attempts. |
| Assuming usage estimates are exact | Internal quotas may drift from billing. | Reconcile provider usage and keep a safety margin. |
| Excluding long streams from concurrency | Multiple streams exhaust all resources. | Measure stream duration and apply dedicated limits. |

## 20. Implementation Checklist

- Define rate limits, token quotas, and concurrency limits separately.
- Cap bytes, context/input tokens, and output tokens per model.
- Reserve and settle token quotas per tenant with atomic updates.
- Limit concurrent requests and long-running streams.
- Set acquire, connect, response, idle, and total request deadlines.
- Ensure cancellation returns permits and releases upstream resources.
- Account for total capacity across all replicas and applications sharing a provider project.
- Bound retries by error type, deadline, and quota.
- Monitor active concurrency, token usage, timeouts, 429s, and cancellations.
- Load test with short requests, long requests, and streaming before finalizing configuration.

## Key Takeaways

Rate limits control request velocity, token quotas control consumption, and concurrency limits control active in-flight tasks. Spring AI applications need to coordinate all three alongside input/output token limits, layered timeouts, and overall deadlines.

In-JVM limits apply only to a single replica; multi-instance systems require shared limiters or controlled quota partitioning. For streaming, separate idle timeouts from total deadlines, propagate cancellations upstream, and release permits on completion, error, or cancellation. Monitor metrics and load test with realistic workloads to align limits with provider capacity and budgets.

## Self-Check Questions

1. What problems do rate limits, token quotas, and concurrency limits each solve?
2. Why must system prompts, history, RAG context, and tool schemas be counted toward the input token budget?
3. Why should token quotas use reservations followed by reconciliation against actual usage?
4. How does `doFinally` help when limiting concurrency on a `Flux`?
5. Distinguish pool acquire timeout, connect timeout, stream idle timeout, and request deadline.
6. Why is an in-JVM semaphore insufficient for cluster-wide concurrency limiting?
7. What should be measured when load-testing long-running streaming requests?
