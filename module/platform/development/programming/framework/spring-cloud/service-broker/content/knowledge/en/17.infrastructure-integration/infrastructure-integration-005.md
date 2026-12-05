# Configuring Timeouts, Concurrency Limits, and API Rate Limits

## Why Must the Broker Control Infrastructure Calls?

A service broker is the orchestration layer between platforms and service-providing systems. Upon receiving provision, update, bind, unbind, or deprovision requests, the broker typically invokes one or more downstream APIs to create databases, issue credentials, configure networking, scale clusters, or reclaim resources.

Provider APIs impose limits on processing time, connection counts, concurrent requests, and requests per time window. Without controlling these limits, a burst deploying many applications can trigger thousands of simultaneous calls, exhausting connection pools, exceeding provider quotas, or leaving workers blocked waiting too long. A slow provider can also cause operation queues to grow unboundedly and degrade other services.

In the `SPRING_CLOUD_SERVICE_BROKER` module, applications are built around the Open Service Broker API (OSB API) using Spring Cloud Open Service Broker. The framework handles the protocol layer; the infrastructure integration layer still needs clear policies for three limit categories:

- **Timeout:** how long a call may wait before concluding no result arrived in time.
- **Concurrency limit / bulkhead:** the maximum number of calls or workflows executing simultaneously.
- **Rate limit:** how many requests the broker may send to a provider per unit of time.

These three limits solve different problems and must work together. Timeouts do not cap in-flight request counts; concurrency limits do not enforce per-minute quotas; rate limits do not prevent a hung request from holding a connection for a long time.

## Distinguishing Timeout, Concurrency, and Rate Limit

| Mechanism | What Does It Limit? | Example | When Limit Is Exceeded |
|---|---|---|---|
| Timeout | Wait duration for a step or entire workflow. | Database creation API must respond within 8 seconds. | Cancel/abort waiting per policy and handle the indeterminate outcome. |
| Concurrency limit | Number of tasks executing simultaneously. | At most 20 requests to the PostgreSQL control plane. | Wait for a slot within bounds or reject/enqueue. |
| Rate limit | Number of requests within a time interval. | At most 120 requests per minute for a provider account. | Wait for a token, reschedule calls, or handle `429 Too Many Requests`. |
| Connection pool limit | Number of network connections held or in use. | At most 50 HTTP connections to a provider. | Requests wait for a connection or fail on pool acquire timeout. |
| Circuit breaker | Whether to keep calling a failing dependency. | Temporarily stop calling provider when error rate crosses threshold. | Open the circuit and fail fast, or route operation to appropriate retry/reconciliation. |

Connection pool limits and circuit breakers complement the three primary mechanisms. They do not replace timeouts, bulkheads, or rate limiters.

## Designing Multi-Layered Timeouts

An HTTP call to a provider can wait at multiple stages. Do not set a single generic timeout and assume every wait stage is covered.

| Timeout Type | Scope | Meaning |
|---|---|---|
| Connection timeout | Establishing TCP/TLS connection. | Bounds the time spent connecting to the provider host. |
| Connection-pool acquire timeout | Waiting to obtain a connection from the pool. | Prevents requests from waiting indefinitely when the pool is exhausted. |
| Response/read timeout | Waiting for response or data from the provider. | Bounds how long the provider has to respond per client config. |
| Per-attempt timeout | A single provider call, including steps configured in the client. | Bounds each individual attempt. |
| Workflow deadline | Entire operation including queuing, retries, and multiple provider calls. | Ensures the operation does not exceed its allotted time budget. |

Timeouts must relate sensibly to one another. For instance, if a workflow has a 30-second deadline, a single provider call cannot wait 45 seconds before retrying. Conversely, setting the response timeout too low can cause the broker to time out while the provider routinely finishes moments later, triggering unnecessary retries.

### Building a Timeout Budget

A timeout budget is the maximum total time allocated across steps in an operation. It can be partitioned as follows:

```text
workflow deadline:          30 seconds
  queue wait:                 3 seconds
  provider call attempt 1:    8 seconds
  backoff:                    2 seconds
  provider call attempt 2:    8 seconds
  persist/reconcile:          5 seconds
  buffer:                     4 seconds
```

This is only an example allocation. Real durations should be based on provider percentile latencies, queue wait times, workflow step counts, and platform constraints. Across sequential provider calls, propagate the remaining deadline down to each step rather than reusing the initial maximum timeout on every step.

A simple formula:

\[
T_{remaining}=T_{deadline}-T_{now}
\]

The timeout for the next call must not exceed the remaining time:

\[
T_{attempt}=\min(T_{configured},T_{remaining})
\]

When `T_remaining` is no longer sufficient for a valid call and result processing, the workflow must terminate per timeout policy or transition to reconciliation. Never start a new retry once the deadline has expired.

### HTTP Timeouts vs. OSB API Operation Timeouts

The timeout of an HTTP request from broker to provider differs from the operation duration tracked by the platform via the OSB API.

- **Provider request timeout:** bounds a single API call from the broker to the provider.
- **Worker/workflow deadline:** bounds internal operation processing time, including queuing, attempts, and backoff.
- **Platform polling duration:** how long the platform keeps polling `last_operation` after the broker returns `202 Accepted`.

If a provision operation may take longer than a suitable HTTP request duration, the broker can accept it asynchronously when the platform sends `accepts_incomplete=true`. The broker returns `202 Accepted` after durably persisting the operation/job, while the worker continues processing and the platform polls `last_operation`. Switching to async does not mean provider calls can run unbounded; workers still need timeouts, deadlines, and recovery mechanisms.

## Configuring Timeouts for WebClient and Reactor Netty

For Spring WebFlux applications or integration components using `WebClient`, Reactor Netty `HttpClient` can be configured to bound connections, connection-pool waits, and responses. Specific APIs may vary across Spring Boot/Reactor Netty versions; use the versions managed by your project's dependency management.

Configuration example:

```java
@Configuration
public class ProviderHttpClientConfiguration {

    @Bean
    WebClient providerWebClient() {
        ConnectionProvider pool = ConnectionProvider.builder("provider-pool")
                .maxConnections(40)
                .pendingAcquireMaxCount(80)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .build();

        HttpClient httpClient = HttpClient.create(pool)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
                .responseTimeout(Duration.ofSeconds(8));

        return WebClient.builder()
                .clientConnector(new ReactorClientHttpConnector(httpClient))
                .build();
    }
}
```

In this example:

- `maxConnections` caps the connection pool.
- `pendingAcquireMaxCount` caps the number of requests waiting for a connection.
- `pendingAcquireTimeout` caps the wait time for a connection.
- `CONNECT_TIMEOUT_MILLIS` caps connection establishment time.
- `responseTimeout` caps the response wait time per Reactor Netty semantics.

A connection pool is not a complete concurrency limiter. A single request may make multiple calls or perform non-connection-holding work; therefore, a dedicated bulkhead is still needed at the provider adapter or operation coordinator layer. Also account for TLS, proxy, DNS, and connection eviction settings appropriate to the real environment.

A publisher-level timeout can be applied at the application layer:

```java
Mono<ProviderResource> createResource(CreateRequest request,
                                      Duration remaining) {
    return providerWebClient.post()
            .uri("/resources")
            .bodyValue(request)
            .retrieve()
            .bodyToMono(ProviderResource.class)
            .timeout(remaining);
}
```

`Mono.timeout` bounds waiting on the publisher at the Reactor layer. It does not prove the provider canceled side effects when the timeout fired. The request may have reached the provider and been processed even though the broker stopped waiting. For create/update/delete operations, idempotency keys and reconciliation are required before reissuing commands.

## Limiting Concurrency with Bulkheads

A bulkhead caps concurrent tasks so a slow dependency cannot consume all broker resources. You can use a semaphore bulkhead, thread-pool bulkhead, or concurrency limits within a reactive pipeline.

For example, Provider A can handle only 15 concurrent requests. The broker configures a semaphore with 15 permits for Provider A's adapter. When all permits are in use, new requests must wait in a bounded queue or be rejected early.

```mermaid
flowchart TD
    R["OSB operations"] --> Q["Bounded queue"]
    Q --> B["Bulkhead: max 15 concurrent calls"]
    B --> P["Provider API"]
    P --> S["Persist result"]
    B -->|"No permits / queue full"| L["Backpressure or controlled error"]
```

### Semaphore Bulkhead

A semaphore bulkhead limits in-flight calls without creating a dedicated thread pool. Example using Resilience4j:

```java
BulkheadConfig config = BulkheadConfig.custom()
        .maxConcurrentCalls(15)
        .maxWaitDuration(Duration.ofMillis(200))
        .build();

Bulkhead bulkhead = Bulkhead.of("provider-a", config);
```

When integrating with Reactor, use the corresponding Resilience4j adapter/operator to apply the bulkhead to the publisher. Exact syntax depends on the Resilience4j version. If no permit becomes available within the wait duration, the broker receives a bulkhead error and can enqueue the operation for bounded retry or return a contextual transient error.

### Limits Per Provider and Per Tenant

Do not use a single global semaphore for all providers if providers have different capacities. Allocate limits per dependency:

| Scope | Example Limit | Goal |
|---|---:|---|
| PostgreSQL control plane provider | 15 concurrent calls | Protect the database management API. |
| Object storage provider | 30 concurrent calls | Utilize separate storage API capacity. |
| Kubernetes API provider | 20 concurrent calls | Avoid overloading the API server. |
| A large tenant | 5 concurrent operations | Prevent one tenant from monopolizing capacity. |

These numbers are examples only. The broker must determine provider quotas, worker capacity, connection pools, and fairness requirements. Provider-wide limits can be combined with per-tenant limits to protect both dependencies and tenants sharing the broker.

## Rate Limiting and Provider Quotas

A rate limiter restricts how many requests may start within a time window. For instance, a provider allows 600 requests per 5 minutes per account. The broker must maintain an equivalent counter or token bucket to stay within quota.

Commonly used algorithms:

| Algorithm | How It Works | Characteristics |
|---|---|---|
| Fixed window | Counts requests in fixed time intervals. | Simple, but can produce bursts at window boundaries. |
| Sliding window | Tracks requests over a sliding window. | Smoother quota enforcement, but requires more state. |
| Token bucket | Tokens refill steadily up to a cap; each request consumes a token. | Allows bounded bursts while controlling average rate. |
| Leaky bucket | Requests are emitted at a relatively steady rate. | Smooths bursts; suits providers requiring even load. |

Token bucket is a common choice when a provider allows both an average rate and a maximum burst. Example:

```text
refill rate: 10 tokens/second
bucket capacity: 30 tokens
cost per API request: 1 token
```

The broker can send up to 30 requests immediately when the bucket is full; afterward, the sustained rate is capped at around 10 requests per second. This is purely an algorithmic example, not an actual quota for a specific provider.

### Rate Limits Must Be Shared Across Multiple Broker Replicas

If each replica maintains an in-memory counter, the aggregate rate can exceed the provider quota. For example, four replicas each allowing 10 requests/second can collectively send roughly 40 requests/second to one account even though the quota is 10.

For shared quotas, use a shared coordination store such as Redis, a database with atomic updates, or a centralized rate-limiting service. Acquiring and consuming tokens must be atomic so two replicas cannot spend the same token. If provider quotas are partitioned by API key, account, project, or endpoint, the limiter partition key must reflect that exact quota scope.

Per-provider-account rate limits can be combined with per-tenant rate limits:

- The provider limiter ensures the broker stays under the global quota.
- The tenant limiter ensures one customer does not exhaust the shared quota.
- Endpoint limiters can separate expensive APIs like cluster creation from lightweight status reads.

## Handling `429 Too Many Requests` and `Retry-After`

A provider may return `429 Too Many Requests` when the broker exceeds quota. Some providers include a `Retry-After` header or custom quota headers indicating when to retry.

The broker should:

1. Parse `Retry-After` in the format supported by the provider (seconds or HTTP-date if specified).
2. Schedule the retry no earlier than the provider's instruction.
3. Combine with exponential backoff and jitter so multiple workers do not retry at the exact same instant.
4. Cap retry attempts and total duration against the workflow deadline.
5. Once the deadline or retry budget is exhausted, transition the operation to an appropriate error/reconciliation state.
6. Record the quota scope, endpoint, and provider request ID for investigation.

Example of exponential backoff with jitter:

\[
T_n=\min(T_{max},T_{base}\times 2^n)+J
\]

Where `J` is random jitter within a chosen range. If the provider sends `Retry-After`, the wait duration must honor that value; never use a shorter backoff to call early. Nor should you retry infinitely if the provider keeps returning `429`.

Not every `4xx` error is retryable. `400`, `401`, `403`, or validation errors usually require fixing the request or permissions first; continuous retries only add load. `429` is a throttling signal; `5xx` or network errors may be retried conditionally if the operation is safe and deadline remains.

## Combining Timeout, Bulkhead, Rate Limiter, and Circuit Breaker

A provider request should pass through protective layers in a consistently designed order:

1. Validate the operation and check remaining deadline.
2. Acquire a token from the rate limiter to enforce call rate.
3. Acquire a bulkhead permit to cap concurrent in-flight calls.
4. Acquire a connection from the pool within the allowed wait time.
5. Execute the HTTP request with connect/response timeouts.
6. Classify the response and retry only when safe and within the retry budget.
7. Persist the outcome and release permits/resources.

A circuit breaker can wrap provider calls to avoid repeatedly hitting a continuously failing dependency. When the circuit is open, the broker should not send new requests to the provider until state allows probing again. A circuit breaker does not replace a rate limiter: a healthy provider can still enforce a low quota, while a failing provider may trip a circuit breaker even at low request rates.

```mermaid
flowchart TD
    O["Operation worker"] --> D["Check deadline"]
    D --> RL["Rate limiter: acquire token"]
    RL --> BH["Bulkhead: acquire permit"]
    BH --> CB["Circuit breaker"]
    CB --> POOL["HTTP connection pool"]
    POOL --> T["Connect / response timeout"]
    T --> API["Provider API"]
    API --> RES["Classify response"]
    RES -->|"Success"| SAVE["Persist result"]
    RES -->|"429 / retryable error"| RETRY["Backoff + jitter + retry budget"]
    RETRY --> D
    RES -->|"Non-retryable error"| FAIL["Record error / reconciliation"]
```

The exact implementation sequence depends on the library and limiter type. Ensure permits are not held while waiting too long for a rate token; if you acquire the bulkhead before the rate token, requests can occupy concurrency slots while still not permitted to call. You can acquire the rate token first, then acquire the permit immediately before the HTTP call. When a permit is unavailable, avoid holding tokens idly for too long; designs can refund tokens or place both checks inside a bounded admission controller.

## Backpressure and Bounded Queues

Concurrency limits only work if queued work is also bounded. An unbounded queue can cause memory to grow without limit when a provider slows down. Configure:

- Maximum pending operations per provider.
- Maximum time an operation may sit in the queue.
- Maximum workers processing each provider type.
- Rejection or transient error policy when the queue is full.
- Priority or fairness mechanisms across provision, update, and deprovision.

Deprovision may deserve priority to reclaim resources and costs; however, do not starve other operations. Define policies based on SLAs and business impact. When the broker returns `202 Accepted`, the job must be durably persisted before confirming acceptance; if the queue is overloaded and the broker cannot guarantee processing, reject intake appropriately rather than returning accepted and leaving the operation stuck indefinitely.

## Integrating Policies with Spring

A clean way to organize this is per-provider configuration and adapters:

```yaml
broker:
  providers:
    postgres-control-plane:
      connect-timeout: 2s
      response-timeout: 8s
      workflow-deadline: 30s
      max-concurrent-calls: 15
      max-pending-calls: 60
      rate-limit:
        permits: 10
        period: 1s
        burst-capacity: 30
    object-storage:
      connect-timeout: 2s
      response-timeout: 12s
      workflow-deadline: 45s
      max-concurrent-calls: 25
      max-pending-calls: 100
      rate-limit:
        permits: 20
        period: 1s
        burst-capacity: 40
```

These values are internal configuration examples, not standard Spring Cloud Open Service Broker properties. Bind them to `@ConfigurationProperties`, validate on startup, and allow environment overrides. Never hard-code provider quotas inside business handlers.

An integration service can coordinate the mechanisms:

```java
public Mono<ProviderResource> provision(
        ProvisionCommand command, Instant deadline) {

    return deadlinePolicy.remaining(deadline)
            .flatMap(remaining -> rateLimiter.acquire("postgres-control-plane"))
            .then(Mono.defer(() -> bulkhead.executeMono(() ->
                    circuitBreaker.executeMono(() ->
                            providerClient.create(command)
                                    .timeout(deadlinePolicy.remainingOrFail(deadline))))));
}
```

This is pseudocode illustrating how to combine admission control and reactive calls; Resilience4j operator signatures, permit acquisition, and `Retry-After` handling depend on library versions. Production code must ensure rate tokens, bulkhead permits, and connections are properly released upon cancellation/timeout; additionally, keep retry policy at a single layer to avoid nested retries across `WebClient`, Resilience4j, and provider SDKs.

Spring Cloud Open Service Broker does not automatically enforce these quotas on provider APIs. Place them inside shared provider adapters or operation coordinators so every provision/update/bind/deprovision handler obeys the same policies.

## Retries Must Be Paired with Idempotency

Timeouts, `429`, and some `5xx` errors can trigger broker retries. However, the broker cannot assume the provider did not execute side effects when a response was lost.

Before retrying a resource-creating or mutating operation:

- Use a stable provider idempotency key for the same operation if the provider supports it.
- Persist the operation ID and request fingerprint before the provider call.
- Look up the resource or provider job after an indeterminate timeout.
- Never generate a new idempotency key when retrying the same operation.
- Stop retrying when the deadline expires, the retry budget runs out, or the error cannot be resolved by waiting.

For example, the provider creates a database successfully, but the broker times out before receiving the response. If the broker resends the create request with a new key, the provider may create a second database. If the provider lacks idempotency support, the broker must search by resource name/marker or move the operation to reconciliation before deciding to recreate.

For `GET` status reads, retries carry less risk than `POST` resource creation, yet still need rate limits and deadlines. For `DELETE`, verify provider semantics to know whether "resource not found" can be treated as the target state achieved.

## Monitoring and Tuning Limits

Never pick timeouts, concurrency, and rate limits purely by guesswork. Measure:

| Metric | Meaning | Used to Tune |
|---|---|---|
| Provider latency p50/p95/p99 | Response latency at percentiles. | Timeouts and workflow budgets. |
| In-flight requests | Number of active provider requests. | Bulkheads and connection pools. |
| Pending acquire time | Wait time for a connection or permit. | Pool size, queue limits, and concurrency. |
| Requests per second | Call rate per provider/account/endpoint. | Rate limiters and quota allocation. |
| HTTP 429 count | Number of throttling responses. | Rate limits, bursts, and retry policies. |
| Timeout/error rate | Ratio of incomplete or failed requests. | Timeouts, circuit breakers, and provider health. |
| Queue depth/age | Pending operations count and age of oldest operation. | Worker capacity, backpressure, and admission policies. |
| Operation duration | Total time from intake to terminal state. | Workflow deadlines and `maximum_polling_duration` aligned with plan/platform. |

Metrics should be labeled with provider, operation type, endpoint class, and normalized outcome. Avoid using `instance_id`, `binding_id`, tenant ID, or arbitrary URLs as high-cardinality metric labels; those IDs belong in controlled logs and traces.

Structured logs should record `operation_id`, provider request ID, attempt number, permit wait time, response status, and state transitions. Never log access tokens, passwords, or request bodies containing secrets.

## Configuration and Operations Checklist

1. Separate timeouts exist for connect, pool acquire, response, and overall workflow.
2. Each provider adapter uses a timeout budget aligned with real latencies.
3. Single-attempt timeouts never exceed the remaining deadline.
4. Connection pools cap both connections and pending requests.
5. Bulkheads cap concurrent calls per provider or dependency.
6. Queues bound depth, wait time, and full-queue behavior.
7. Rate limiters reflect the exact quota scope of the provider account/API key/endpoint.
8. Rate limits are shared across replicas whenever quotas are shared.
9. `429` and `Retry-After` are handled per provider guidance, with backoff/jitter and retry budgets.
10. Retries apply only to appropriate errors and side effects with idempotency/reconciliation.
11. Circuit breakers prevent repeatedly calling failing dependencies.
12. Async OSB operations are durably persisted before returning `202 Accepted`.
13. Worker timeouts or restarts neither lose operations nor produce duplicate side effects.
14. Metrics exist for latency, concurrency, queues, rates, timeouts, `429`, and operation duration.
15. Secrets never appear in logs, metric labels, or trace attributes.

## Conclusion

Timeouts cap wait durations; bulkheads cap active concurrent calls; rate limiters cap request submission rates. Combining them with connection pools, backpressure, circuit breakers, and controlled retries helps the broker protect both providers and its own resources. With Spring Cloud Service Broker, configure policies per provider, share them across handlers, and tie them to OSB API operation deadlines. Crucially, a timeout does not prove the provider avoided side effects: every retry that creates or modifies resources must rely on idempotency keys, status lookups, and reconciliation when outcomes are indeterminate.
